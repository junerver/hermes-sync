"""CLI entry point for hermes-sync."""

import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from . import __version__
from .backup import create_backup, list_backups
from .manifest import BackupManifest
from .restore import RestoreError, preview_restore, read_manifest, restore_backup

console = Console()


@click.group()
@click.version_option(version=__version__, prog_name="hermes-sync")
def main() -> None:
    """Hermes Sync - Backup and restore Hermes Agent configuration across machines."""


@main.command()
@click.option("--output", "-o", type=click.Path(), default=None, help="Output zip path (auto-generated if omitted)")
@click.option("--hermes-home", type=str, default=None, help="Override Hermes home directory")
@click.option("--exclude-env", is_flag=True, help="Exclude .env file (API keys)")
@click.option("--exclude-auth", is_flag=True, help="Exclude auth.json file")
def backup(
    output: str | None,
    hermes_home: str | None,
    exclude_env: bool,
    exclude_auth: bool,
) -> None:
    """Backup Hermes configuration to a zip archive."""
    from .detector import detect_hermes_home

    try:
        home = detect_hermes_home(hermes_home)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    console.print(f"[dim]Hermes home:[/dim] {home}")

    output_path = Path(output) if output else None
    flags = []
    if exclude_env:
        flags.append("excluding .env")
    if exclude_auth:
        flags.append("excluding auth.json")
    if flags:
        console.print(f"[dim]Options:[/dim] {', '.join(flags)}")

    try:
        zip_path, manifest = create_backup(
            output_path=output_path,
            hermes_home=hermes_home,
            exclude_env=exclude_env,
            exclude_auth=exclude_auth,
        )
    except Exception as e:
        console.print(f"[red]Backup failed:[/red] {e}")
        sys.exit(1)

    console.print()
    console.print(
        Panel(
            f"[green]✓ Backup created successfully[/green]\n\n"
            f"[dim]File:[/dim]  {zip_path}\n"
            f"[dim]Files:[/dim] {manifest.total_files}\n"
            f"[dim]Size:[/dim]  {BackupManifest._format_size(manifest.total_size_bytes)}",
            title="Hermes Backup",
            border_style="green",
        )
    )


@main.command("list")
@click.argument("archive", type=click.Path(exists=True))
def list_cmd(archive: str) -> None:
    """List backups in a zip archive."""
    zip_path = Path(archive)

    try:
        manifests = list_backups(zip_path)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    if not manifests:
        console.print("[yellow]No backups found in archive.[/yellow]")
        sys.exit(1)

    table = Table(title="Backups in Archive")
    table.add_column("Hostname", style="cyan")
    table.add_column("Platform", style="green")
    table.add_column("Created", style="yellow")
    table.add_column("Files", justify="right")
    table.add_column("Size", justify="right")
    table.add_column("Hermes Home", style="dim")

    for m in manifests:
        table.add_row(
            m.hostname,
            m.platform,
            m.created_at[:19] if m.created_at else "unknown",
            str(m.total_files),
            BackupManifest._format_size(m.total_size_bytes),
            m.hermes_home,
        )

    console.print(table)


@main.command()
@click.argument("archive", type=click.Path(exists=True))
@click.option("--hermes-home", type=str, default=None, help="Override target Hermes home directory")
@click.option("--dry-run", is_flag=True, help="Show what would be restored without writing")
@click.option("--yes", "-y", is_flag=True, help="Skip confirmation prompt")
def restore(
    archive: str,
    hermes_home: str | None,
    dry_run: bool,
    yes: bool,
) -> None:
    """Restore Hermes configuration from a backup archive.

    Before restoring, a safety backup of the current Hermes state is created
    automatically to allow rollback if something goes wrong.
    """
    zip_path = Path(archive)

    # Read manifest
    try:
        manifest = read_manifest(zip_path)
    except RestoreError as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    # Show backup info
    console.print()
    console.print(Panel(manifest.summary(), title="Backup Info", border_style="blue"))

    # Validate paths early
    from .detector import detect_hermes_home
    from .restore import validate_manifest_paths

    try:
        home = detect_hermes_home(hermes_home)
        validate_manifest_paths(home, manifest.files)
    except (RestoreError, Exception) as e:
        console.print(f"\n[red]Validation failed:[/red] {e}")
        sys.exit(1)

    # Preview changes
    try:
        preview = preview_restore(zip_path, hermes_home)
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        sys.exit(1)

    if preview["will_create"]:
        console.print(f"\n[green]Will create ({len(preview['will_create'])} files):[/green]")
        for f in preview["will_create"][:10]:
            console.print(f"  + {f}")
        if len(preview["will_create"]) > 10:
            console.print(f"  ... and {len(preview['will_create']) - 10} more")

    if preview["will_overwrite"]:
        console.print(f"\n[yellow]Will overwrite ({len(preview['will_overwrite'])} files):[/yellow]")
        for f in preview["will_overwrite"][:10]:
            console.print(f"  ~ {f}")
        if len(preview["will_overwrite"]) > 10:
            console.print(f"  ... and {len(preview['will_overwrite']) - 10} more")

    if dry_run:
        console.print("\n[dim]Dry run — no files were modified.[/dim]")
        return

    # Confirm
    if not yes:
        total = len(preview["will_create"]) + len(preview["will_overwrite"])
        console.print(
            "\n[yellow]⚠ A safety backup of your current Hermes state will be "
            "created before restoring.[/yellow]"
        )
        if not click.confirm(f"Restore {total} files to Hermes home?"):
            console.print("[dim]Cancelled.[/dim]")
            return

    # Execute restore (includes pre-restore backup)
    try:
        stats = restore_backup(zip_path, hermes_home=hermes_home)
    except RestoreError as e:
        console.print(f"\n[red]Restore failed:[/red] {e}")
        sys.exit(1)

    console.print()
    pre_backup = stats.get("pre_restore_backup", "")
    console.print(
        Panel(
            f"[green]✓ Restore completed[/green]\n\n"
            f"[dim]Restored:[/dim]      {stats['restored']} files\n"
            f"[dim]Dirs created:[/dim]  {stats['created_dirs']}\n\n"
            f"[cyan]Safety backup:[/cyan] {pre_backup}\n"
            f"[dim]If anything went wrong, you can restore from the safety backup.[/dim]",
            title="Hermes Restore",
            border_style="green",
        )
    )


if __name__ == "__main__":
    main()
