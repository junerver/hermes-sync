"""Backup logic: scan Hermes home → collect files → create zip."""

import os
import zipfile
from pathlib import Path

from .constants import CRITICAL_FILES, INCLUDED_DIRS, should_include_file
from .detector import detect_hermes_home, get_hostname, get_platform_name
from .manifest import BackupManifest

MANIFEST_PATH = "manifest.json"


def collect_files(
    hermes_home: Path,
    exclude_env: bool = False,
    exclude_auth: bool = False,
) -> list[Path]:
    """Collect all files to back up from the Hermes home directory.

    Args:
        hermes_home: Path to the Hermes home directory.
        exclude_env: If True, skip .env file.
        exclude_auth: If True, skip auth.json file.

    Returns:
        Sorted list of absolute paths to include in backup.
    """
    collected: list[Path] = []

    # 1. Collect critical files
    for filename in CRITICAL_FILES:
        if exclude_env and filename == ".env":
            continue
        if exclude_auth and filename == "auth.json":
            continue
        filepath = hermes_home / filename
        if filepath.is_file() and not filepath.is_symlink():
            collected.append(filepath)

    home_resolved = hermes_home.resolve()

    # 2. Collect from included directories
    for dir_name in INCLUDED_DIRS:
        dir_path = hermes_home / dir_name
        if dir_path.is_symlink() or not dir_path.is_dir():
            continue
        for file_path in _walk_included_dir(dir_path, home_resolved):
            collected.append(file_path)

    return sorted(set(collected))


def _walk_included_dir(dir_path: Path, hermes_home_resolved: Path) -> list[Path]:
    """Walk an included directory and yield files that pass filters."""
    result: list[Path] = []
    try:
        for item in dir_path.rglob("*"):
            if not item.is_file():
                continue
            # Skip symlinks to avoid leaking external files
            if item.is_symlink():
                continue
            try:
                if not item.resolve().is_relative_to(hermes_home_resolved):
                    continue
            except OSError:
                continue
            rel = item.relative_to(dir_path.parent)
            if should_include_file(rel):
                result.append(item)
    except PermissionError:
        pass  # Skip dirs we can't read
    return result


def create_backup(
    output_path: Path | None = None,
    hermes_home: str | None = None,
    exclude_env: bool = False,
    exclude_auth: bool = False,
) -> tuple[Path, BackupManifest]:
    """Create a backup zip of the Hermes home directory.

    Args:
        output_path: Where to write the zip. Auto-generated if None.
        hermes_home: Override for Hermes home detection.
        exclude_env: Skip .env file.
        exclude_auth: Skip auth.json file.

    Returns:
        Tuple of (output_path, manifest).
    """
    home = detect_hermes_home(hermes_home)
    files = collect_files(home, exclude_env=exclude_env, exclude_auth=exclude_auth)

    # Build manifest
    hostname = get_hostname()
    manifest = BackupManifest(
        hostname=hostname,
        platform=get_platform_name(),
        hermes_home=str(home),
        total_files=len(files),
    )

    # Determine output path with random suffix to avoid collision
    if output_path is None:
        import random
        import string
        from datetime import datetime

        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        rand = "".join(random.choices(string.ascii_lowercase + string.digits, k=4))
        output_path = Path(f"hermes-backup-{hostname}-{ts}-{rand}.zip")

    # Ensure parent directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Create zip
    total_size = 0
    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as zf:
        # Write manifest first
        zf.writestr(MANIFEST_PATH, manifest.to_bytes())

        # Write collected files using POSIX paths
        for file_path in files:
            rel = file_path.relative_to(home)
            arcname = rel.as_posix()  # Always use forward slashes
            zf.write(file_path, arcname)
            total_size += file_path.stat().st_size
            manifest.files.append(arcname)

    # Update manifest with final stats and rewrite
    manifest.total_size_bytes = total_size
    manifest.total_files = len(manifest.files)

    # Re-open and update manifest with correct totals
    _update_manifest_in_zip(output_path, manifest)

    return output_path, manifest


def _update_manifest_in_zip(zip_path: Path, manifest: BackupManifest) -> None:
    """Update the manifest.json inside an existing zip file."""
    import shutil
    import tempfile

    tmp_fd, tmp_path = tempfile.mkstemp(suffix=".zip")
    os.close(tmp_fd)  # Close fd immediately to avoid leak
    tmp = Path(tmp_path)
    try:
        with (
            zipfile.ZipFile(zip_path, "r") as zin,
            zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout,
        ):
            for item in zin.infolist():
                if item.filename == MANIFEST_PATH:
                    zout.writestr(item, manifest.to_bytes())
                else:
                    zout.writestr(item, zin.read(item.filename))
        shutil.move(str(tmp), str(zip_path))
    finally:
        if tmp.exists():
            tmp.unlink()


def list_backups(zip_path: Path) -> list[BackupManifest]:
    """List all backup manifests in a zip archive.

    Args:
        zip_path: Path to the backup zip file.

    Returns:
        List of BackupManifest objects found in the archive.
    """
    manifests: list[BackupManifest] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        if MANIFEST_PATH in zf.namelist():
            data = zf.read(MANIFEST_PATH)
            manifests.append(BackupManifest.from_bytes(data))
    return manifests
