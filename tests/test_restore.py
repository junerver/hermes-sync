"""Tests for restore module."""

import zipfile
from pathlib import Path

import pytest

from hermes_sync import restore as restore_module
from hermes_sync.backup import create_backup
from hermes_sync.manifest import BackupManifest
from hermes_sync.restore import (
    RestoreError,
    get_backup_files,
    preview_restore,
    read_manifest,
    restore_backup,
    validate_manifest_paths,
)


class TestValidateManifestPaths:
    """Test path security validation (#1 from review)."""

    def test_valid_relative_paths(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        validate_manifest_paths(home, ["config.yaml", "skills/test/SKILL.md"])

    def test_rejects_parent_traversal(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Unsafe path component"):
            validate_manifest_paths(home, ["../outside.txt"])

    def test_rejects_deep_traversal(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Unsafe path component"):
            validate_manifest_paths(home, ["skills/../../outside.txt"])

    def test_rejects_absolute_posix_path(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Absolute path"):
            validate_manifest_paths(home, ["/tmp/outside.txt"])

    def test_rejects_windows_drive_path(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Windows drive"):
            validate_manifest_paths(home, ["C:\\Users\\test\\file.txt"])

    def test_rejects_unc_path(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="UNC path"):
            validate_manifest_paths(home, ["\\\\server\\share\\file.txt"])

    def test_rejects_backslash_paths(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Backslash"):
            validate_manifest_paths(home, ["skills\\test\\SKILL.md"])

    def test_rejects_empty_path(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Empty path"):
            validate_manifest_paths(home, [""])

    def test_rejects_dot_component(self, tmp_path: Path):
        home = tmp_path / ".hermes"
        home.mkdir()
        with pytest.raises(RestoreError, match="Unsafe path component"):
            validate_manifest_paths(home, ["./config.yaml"])


class TestReadManifest:
    def test_reads_valid_manifest(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        m = read_manifest(output)
        assert m.total_files > 0
        assert m.hostname != ""

    def test_invalid_zip_raises(self, tmp_path: Path):
        bad_zip = tmp_path / "bad.zip"
        bad_zip.write_text("not a zip")
        with pytest.raises(RestoreError, match="Invalid zip"):
            read_manifest(bad_zip)

    def test_missing_manifest_raises(self, tmp_path: Path):
        no_manifest = tmp_path / "no-manifest.zip"
        with zipfile.ZipFile(no_manifest, "w") as zf:
            zf.writestr("dummy.txt", "hello")
        with pytest.raises(RestoreError, match="no manifest"):
            read_manifest(no_manifest)

    def test_nonexistent_file_raises(self, tmp_path: Path):
        with pytest.raises(RestoreError, match="not found"):
            read_manifest(tmp_path / "nonexistent.zip")


class TestPreviewRestore:
    def test_shows_files_to_create(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        target.mkdir()
        (target / ".hermes").mkdir()

        result = preview_restore(output, str(target / ".hermes"))
        assert len(result["will_create"]) > 0

    def test_shows_files_to_overwrite(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        target.mkdir()
        (target / ".hermes").mkdir()
        (target / ".hermes" / "config.yaml").write_text("existing")

        result = preview_restore(output, str(target / ".hermes"))
        assert "config.yaml" in result["will_overwrite"]

    def test_rejects_malicious_manifest(self, fake_hermes: Path, tmp_path: Path):
        """Preview should reject manifest with path traversal."""
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Tamper the manifest to include a malicious path
        _tamper_manifest(output, ["../outside.txt"])

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        with pytest.raises(RestoreError, match="Unsafe path component"):
            preview_restore(output, str(target / ".hermes"))


class TestRestoreBackup:
    def test_restores_files(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        stats = restore_backup(output, hermes_home=str(target / ".hermes"))
        assert stats["restored"] > 0
        assert (target / ".hermes" / "config.yaml").exists()

    def test_restores_skills(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        restore_backup(output, hermes_home=str(target / ".hermes"))
        skills_dir = target / ".hermes" / "skills"
        assert skills_dir.exists()

    def test_dry_run_returns_stats(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        stats = restore_backup(
            output, hermes_home=str(target / ".hermes"), dry_run=True
        )
        assert stats["restored"] == 0
        assert stats["would_create"] > 0

    def test_creates_pre_restore_backup(self, fake_hermes: Path, tmp_path: Path):
        """Test that a safety backup is created before restore (#extra requirement)."""
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)
        # Pre-create a config file
        (target / ".hermes" / "config.yaml").write_text("old config")

        stats = restore_backup(output, hermes_home=str(target / ".hermes"))
        pre_backup = str(stats.get("pre_restore_backup", ""))
        assert pre_backup != ""
        assert Path(pre_backup).exists()

    def test_fails_on_missing_zip_entries(self, fake_hermes: Path, tmp_path: Path):
        """Restore should fail if manifest declares files not in zip (#3)."""
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Tamper: add a fake entry to manifest that doesn't exist in zip
        _tamper_manifest(
            output,
            ["config.yaml", "nonexistent_file.txt"],
        )

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        with pytest.raises(RestoreError, match="missing"):
            restore_backup(output, hermes_home=str(target / ".hermes"))

    def test_rejects_path_traversal_in_manifest(
        self, fake_hermes: Path, tmp_path: Path
    ):
        """Restore should reject manifest with unsafe paths (#1)."""
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        _tamper_manifest(output, ["../outside.txt"])

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        with pytest.raises(RestoreError, match="Unsafe"):
            restore_backup(output, hermes_home=str(target / ".hermes"))

    def test_rolls_back_target_copy_failure(
        self, fake_hermes: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ):
        """Target copy failures should not leave a partially restored home."""
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))
        _tamper_manifest(output, ["config.yaml", "SOUL.md"])

        target_home = tmp_path / "restore_target" / ".hermes"
        target_home.mkdir(parents=True)
        (target_home / "config.yaml").write_text("old config")
        (target_home / "SOUL.md").write_text("old soul")

        real_copy2 = restore_module.shutil.copy2
        state = {"target_copies": 0, "failed": False}

        def fail_second_target_copy(src, dst, *args, **kwargs):
            dst_path = Path(dst)
            if dst_path.is_relative_to(target_home):
                rel = dst_path.relative_to(target_home)
                if "backups" not in rel.parts:
                    state["target_copies"] += 1
                    if state["target_copies"] == 2 and not state["failed"]:
                        state["failed"] = True
                        raise OSError("simulated target copy failure")
            return real_copy2(src, dst, *args, **kwargs)

        monkeypatch.setattr(restore_module.shutil, "copy2", fail_second_target_copy)

        with pytest.raises(RestoreError, match="rolled back"):
            restore_backup(output, hermes_home=str(target_home))

        assert (target_home / "config.yaml").read_text() == "old config"
        assert (target_home / "SOUL.md").read_text() == "old soul"


class TestGetBackupFiles:
    def test_lists_files(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        files = get_backup_files(output)
        assert "config.yaml" in files
        assert "manifest.json" not in files


def _tamper_manifest(zip_path: Path, fake_files: list[str]) -> None:
    """Helper: replace manifest in zip with one containing fake file list."""
    import json
    import shutil
    import tempfile

    tmp_fd, tmp_path_str = tempfile.mkstemp(suffix=".zip")
    import os

    os.close(tmp_fd)
    tmp = Path(tmp_path_str)

    try:
        with zipfile.ZipFile(zip_path, "r") as zin:
            old_manifest = BackupManifest.from_bytes(zin.read("manifest.json"))
            old_manifest.files = fake_files
            old_manifest.total_files = len(fake_files)

            with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    if item.filename == "manifest.json":
                        zout.writestr(item, old_manifest.to_bytes())
                    else:
                        zout.writestr(item, zin.read(item.filename))
        shutil.move(str(tmp), str(zip_path))
    finally:
        if tmp.exists():
            tmp.unlink()
