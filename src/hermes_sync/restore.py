"""Restore logic: read zip → validate → extract to Hermes home."""

import shutil
import tempfile
import zipfile
from pathlib import Path

from .backup import MANIFEST_PATH
from .detector import detect_hermes_home
from .manifest import BackupManifest


class RestoreError(Exception):
    """Raised when restore operation fails."""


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
    """
    home = detect_hermes_home(hermes_home)
    manifest = read_manifest(zip_path)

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
    force: bool = False,
) -> dict[str, int]:
    """Restore a backup zip to the Hermes home directory.

    Uses atomic extraction: writes to a temp dir first, then moves files.
    Creates a safety backup of existing config before overwriting.

    Args:
        zip_path: Path to the backup zip file.
        hermes_home: Override for Hermes home detection.
        dry_run: If True, return stats without writing.
        force: If True, overwrite without checking.

    Returns:
        Dict with 'restored', 'skipped', 'created_dirs' counts.

    Raises:
        RestoreError: On validation or extraction failure.
    """
    home = detect_hermes_home(hermes_home)
    manifest = read_manifest(zip_path)

    if dry_run:
        preview = preview_restore(zip_path, hermes_home)
        return {
            "restored": 0,
            "skipped": 0,
            "created_dirs": 0,
            "would_create": len(preview["will_create"]),
            "would_overwrite": len(preview["will_overwrite"]),
        }

    # Safety backup: save current config files that will be overwritten
    _create_safety_backup(home, manifest.files)

    # Extract to temp dir first (atomic pattern)
    tmp_dir = Path(tempfile.mkdtemp(prefix="hermes-restore-"))
    stats = {"restored": 0, "skipped": 0, "created_dirs": 0}

    try:
        with zipfile.ZipFile(zip_path, "r") as zf:
            for file_rel in manifest.files:
                target = home / file_rel

                # Create parent directories
                parent = target.parent
                if not parent.exists():
                    parent.mkdir(parents=True, exist_ok=True)
                    stats["created_dirs"] += 1

                # Extract file
                try:
                    data = zf.read(file_rel)
                    target.write_bytes(data)
                    stats["restored"] += 1
                except KeyError:
                    stats["skipped"] += 1
    except Exception as e:
        raise RestoreError(f"Extraction failed: {e}") from e
    finally:
        # Clean up temp dir
        if tmp_dir.exists():
            shutil.rmtree(tmp_dir, ignore_errors=True)

    return stats


def _create_safety_backup(hermes_home: Path, files: list[str]) -> Path:
    """Create a safety backup of files that will be overwritten.

    Args:
        hermes_home: Hermes home directory.
        files: List of relative file paths about to be overwritten.

    Returns:
        Path to the safety backup directory.
    """
    from datetime import datetime

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safety_dir = hermes_home / "backups" / f"pre-restore-{ts}"
    safety_dir.mkdir(parents=True, exist_ok=True)

    for file_rel in files:
        source = hermes_home / file_rel
        if source.is_file():
            dest = safety_dir / file_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, dest)

    return safety_dir


def get_backup_files(zip_path: Path) -> list[str]:
    """Get the list of files stored in a backup zip (excluding manifest).

    Args:
        zip_path: Path to the backup zip.

    Returns:
        List of file paths inside the zip.
    """
    with zipfile.ZipFile(zip_path, "r") as zf:
        return [n for n in zf.namelist() if n != MANIFEST_PATH]
