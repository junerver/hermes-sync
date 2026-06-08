"""Tests for restore module."""

import zipfile
from pathlib import Path

import pytest

from hermes_sync.backup import create_backup
from hermes_sync.manifest import BackupManifest
from hermes_sync.restore import (
    RestoreError,
    get_backup_files,
    preview_restore,
    read_manifest,
    restore_backup,
)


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
        # Create backup
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Preview against empty target
        target = tmp_path / "restore_target"
        target.mkdir()
        (target / ".hermes").mkdir()

        result = preview_restore(output, str(target / ".hermes"))
        assert len(result["will_create"]) > 0

    def test_shows_files_to_overwrite(self, fake_hermes: Path, tmp_path: Path):
        # Create backup
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Create target with existing config.yaml
        target = tmp_path / "restore_target"
        target.mkdir()
        (target / ".hermes").mkdir()
        (target / ".hermes" / "config.yaml").write_text("existing")

        result = preview_restore(output, str(target / ".hermes"))
        assert "config.yaml" in result["will_overwrite"]


class TestRestoreBackup:
    def test_restores_files(self, fake_hermes: Path, tmp_path: Path):
        # Create backup
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Create empty target
        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        stats = restore_backup(output, hermes_home=str(target / ".hermes"))
        assert stats["restored"] > 0

        # Verify files exist
        assert (target / ".hermes" / "config.yaml").exists()

    def test_restores_skills(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)

        restore_backup(output, hermes_home=str(target / ".hermes"))
        # Check skill files were restored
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
        assert stats["restored"] == 0  # dry run doesn't restore
        assert stats["would_create"] > 0

    def test_creates_safety_backup(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "restore_target"
        (target / ".hermes").mkdir(parents=True)
        # Pre-create a config file
        (target / ".hermes" / "config.yaml").write_text("old config")

        restore_backup(output, hermes_home=str(target / ".hermes"))
        # Safety backup should exist
        backups_dir = target / ".hermes" / "backups"
        assert backups_dir.exists()
        assert any(backups_dir.iterdir())


class TestGetBackupFiles:
    def test_lists_files(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        files = get_backup_files(output)
        assert "config.yaml" in files
        assert "manifest.json" not in files
