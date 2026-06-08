"""Restore logic: read zip → validate → extract to Hermes home."""

import os
import shutil
import tempfile
import zipfile
from pathlib import Path

from .backup import MANIFEST_PATH, create_backup
from .detector import detect_hermes_home
from .manifest import BackupManifest


class RestoreError(Exception):
    """Raised when restore operation fails."""


def validate_manifest_paths(hermes_home: Path, files: list[str]) -> None:
    """Validate all paths in manifest are safe relative paths.

    Checks:
    - No empty paths
    - No '.' or '..' components
    - No absolute paths
    - No Windows drive letters or UNC paths
    - Resolved path must be within hermes_home

    Args:
        hermes_home: Target Hermes home directory.
        files: List of relative file paths from manifest.

    Raises:
        RestoreError: If any path is unsafe.
    """
    home_resolved = hermes_home.resolve()

    for file_path in files:
        if not file_path:
            raise RestoreError(f"Empty path in manifest")

        p = Path(file_path)

        # Check for absolute paths (POSIX root or Windows drive)
        if p.is_absolute():
            raise RestoreError(f"Absolute path not allowed: {file_path}")

        # Check for Windows UNC paths
        if file_path.startswith("\\\\") or file_path.startswith("//"):
            raise RestoreError(f"UNC path not allowed: {file_path}")

        # Check for Windows drive letters (e.g. C:\...)
        if len(file_path) >= 2 and file_path[1] == ":":
            raise RestoreError(f"Windows drive path not allowed: {file_path}")

        # Check for backslash separators (Windows-style paths)
        if "\\" in file_path:
            raise RestoreError(
                f"Backslash path not allowed (use forward slashes): {file_path}"
            )

        # Check each component (from raw string to catch ./ patterns)
        raw_parts = file_path.replace("\\", "/").split("/")
        for part in raw_parts:
            if part in (".", "..", ""):
                raise RestoreError(
                    f"Unsafe path component '{part}' in: {file_path}"
                )

        # Final check: resolved path must be within hermes_home
        try:
            resolved = (hermes_home / file_path).resolve()
            if not resolved.is_relative_to(home_resolved):
                raise RestoreError(
                    f"Path escapes hermes_home after resolve: {file_path}"
                )
        except (ValueError, OSError) as e:
            raise RestoreError(f"Invalid path '{file_path}': {e}") from e


def read_manifest(zip_path: Path) -> BackupManifest:
    """Read the manifest from a backup zip.

    Args:
        zip_path: Path to the backup zip file.

    Returns:
        BackupManifest from the archive.

    Raises:
        RestoreError: If zip is invalid or has no manifest.
    """
    if not zip_path.is_file():
        raise RestoreError(f"Backup file not found: {zip_path}")

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            if MANIFEST_PATH not in zf.namelist():
                raise RestoreError("Archive has no manifest.json — not a valid Hermes backup")
            return BackupManifest.from_bytes(zf.read(MANIFEST_PATH))
    except zipfile.BadZipFile as e:
        raise RestoreError(f"Invalid zip file: {e}") from e


def preview_restore(
    zip_path: Path,
    hermes_home: str | None = None,
) -> dict[str, list[str]]:
    """Preview what would be restored without writing anything.

    Args:
        zip_path: Path to the backup zip file.
        hermes_home: Override for Hermes home detection.

    Returns:
        Dict with 'will_create', 'will_overwrite', 'will_skip' lists.

    Raises:
        RestoreError: If manifest paths are unsafe.
    """
    home = detect_hermes_home(hermes_home)
    manifest = read_manifest(zip_path)

    # Validate paths before any operations
    validate_manifest_paths(home, manifest.files)

    result: dict[str, list[str]] = {
        "will_create": [],
        "will_overwrite": [],
        "will_skip": [],
    }

    for file_rel in manifest.files:
        target = home / file_rel
        if target.exists():
            result["will_overwrite"].append(file_rel)
        else:
            result["will_create"].append(file_rel)

    return result


def restore_backup(
    zip_path: Path,
    hermes_home: str | None = None,
    dry_run: bool = False,
) -> dict[str, int | str]:
    """Restore a backup zip to the Hermes home directory.

    Uses staging pattern: extracts to temp dir first, validates completeness,
    then copies to target. Creates a pre-restore backup of current state.

    Args:
        zip_path: Path to the backup zip file.
        hermes_home: Override for Hermes home detection.
        dry_run: If True, return stats without writing.

    Returns:
        Dict with 'restored', 'skipped', 'created_dirs', 'pre_restore_backup' counts.

    Raises:
        RestoreError: On validation or extraction failure.
    """
    home = detect_hermes_home(hermes_home)
    manifest = read_manifest(zip_path)

    # Validate all paths are safe
    validate_manifest_paths(home, manifest.files)

    if dry_run:
        preview = preview_restore(zip_path, hermes_home)
        return {
            "restored": 0,
            "skipped": 0,
            "created_dirs": 0,
            "pre_restore_backup": "",
            "would_create": len(preview["will_create"]),
            "would_overwrite": len(preview["will_overwrite"]),
        }

    # ── Step 1: Verify archive completeness ──
    with zipfile.ZipFile(zip_path, "r") as zf:
        zip_entries = set(zf.namelist())
        missing = [f for f in manifest.files if f not in zip_entries]
        if missing:
            raise RestoreError(
                f"Archive is missing {len(missing)} files declared in manifest: "
                + ", ".join(missing[:5])
                + ("..." if len(missing) > 5 else "")
            )

    # ── Step 2: Pre-restore backup (safety net) ──
    from datetime import datetime

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safety_dir = home / "backups" / f"pre-restore-{ts}"
    safety_dir.mkdir(parents=True, exist_ok=True)

    # Backup files that will be overwritten
    for file_rel in manifest.files:
        source = home / file_rel
        if source.is_file() and not source.is_symlink():
            dest = safety_dir / file_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)

    # ── Step 3: Stage in temp dir ──
    tmp_dir = Path(tempfile.mkdtemp(prefix="hermes-restore-"))
    stats: dict[str, int | str] = {
        "restored": 0,
        "skipped": 0,
        "created_dirs": 0,
        "pre_restore_backup": str(safety_dir),
    }

    try:
        # Extract all files to staging area
        with zipfile.ZipFile(zip_path, "r") as zf:
            for file_rel in manifest.files:
                stage_target = tmp_dir / file_rel
                stage_target.parent.mkdir(parents=True, exist_ok=True)
                data = zf.read(file_rel)
                stage_target.write_bytes(data)

        # ── Step 4: Copy from staging to target ──
        for file_rel in manifest.files:
            source = tmp_dir / file_rel
            target = home / file_rel

            parent = target.parent
            if not parent.exists():
                parent.mkdir(parents=True, exist_ok=True)
                stats["created_dirs"] = int(stats["created_dirs"]) + 1

            shutil.copy2(source, target)
            stats["restored"] = int(stats["restored"]) + 1

    except Exception as e:
        raise RestoreError(f"Extraction failed: {e}") from e
    finally:
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return stats  # type: ignore[return-value]


def get_backup_files(zip_path: Path) -> list[str]:
    """Get the list of files stored in a backup zip (excluding manifest).

    Args:
        zip_path: Path to the backup zip.

    Returns:
        List of file paths inside the zip.
    """
    with zipfile.ZipFile(zip_path, "r") as zf:
        return [n for n in zf.namelist() if n != MANIFEST_PATH]
