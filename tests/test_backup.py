"""Tests for backup module."""

import zipfile
from pathlib import Path

from hermes_sync.backup import (
    MANIFEST_PATH,
    collect_files,
    create_backup,
    list_backups,
)
from hermes_sync.manifest import BackupManifest


class TestCollectFiles:
    def test_collects_config_yaml(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        file_names = [f.name for f in files]
        assert "config.yaml" in file_names

    def test_collects_env(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        file_names = [f.name for f in files]
        assert ".env" in file_names

    def test_collects_skills(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        rel_paths = [str(f.relative_to(fake_hermes)) for f in files]
        assert any("skills" in p for p in rel_paths)

    def test_collects_memories(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        rel_paths = [str(f.relative_to(fake_hermes)) for f in files]
        assert any("memories" in p for p in rel_paths)

    def test_collects_cron_jobs(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        rel_paths = [str(f.relative_to(fake_hermes)) for f in files]
        assert "cron/jobs.json" in rel_paths

    def test_excludes_state_db(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        file_names = [f.name for f in files]
        assert "state.db" not in file_names

    def test_excludes_logs(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        rel_paths = [str(f.relative_to(fake_hermes)) for f in files]
        assert not any("logs/" in p for p in rel_paths)

    def test_exclude_env_flag(self, fake_hermes: Path):
        files = collect_files(fake_hermes, exclude_env=True)
        file_names = [f.name for f in files]
        assert ".env" not in file_names

    def test_exclude_auth_flag(self, fake_hermes: Path):
        files = collect_files(fake_hermes, exclude_auth=True)
        file_names = [f.name for f in files]
        assert "auth.json" not in file_names

    def test_excludes_lock_files(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        file_names = [f.name for f in files]
        assert not any(n.endswith(".lock") for n in file_names)

    def test_excludes_usage_json(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        rel_paths = [str(f.relative_to(fake_hermes)) for f in files]
        assert "skills/.usage.json" not in rel_paths

    def test_returns_sorted(self, fake_hermes: Path):
        files = collect_files(fake_hermes)
        assert files == sorted(files)

    def test_excludes_symlinks(self, fake_hermes: Path):
        """Symlinks should be excluded from backup (#5)."""
        # Create a symlink to an external file
        external = fake_hermes.parent / "external_secret.txt"
        external.write_text("secret content")
        link = fake_hermes / "skills" / "external_link.txt"
        link.symlink_to(external)

        files = collect_files(fake_hermes)
        file_names = [f.name for f in files]
        assert "external_link.txt" not in file_names

    def test_excludes_symlinked_included_directory(self, tmp_path: Path):
        """Included dirs that are symlinks should not leak external files."""
        hermes_home = tmp_path / ".hermes"
        hermes_home.mkdir()
        (hermes_home / "config.yaml").write_text("model: test")

        external = tmp_path / "external_skills"
        external.mkdir()
        (external / "secret.txt").write_text("external secret")
        (hermes_home / "skills").symlink_to(external, target_is_directory=True)

        files = collect_files(hermes_home)
        rel_paths = [f.relative_to(hermes_home).as_posix() for f in files]
        assert "config.yaml" in rel_paths
        assert "skills/secret.txt" not in rel_paths


class TestCreateBackup:
    def test_creates_zip_file(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        zip_path, manifest = create_backup(
            output_path=output, hermes_home=str(fake_hermes)
        )
        assert zip_path.exists()
        assert zip_path.suffix == ".zip"

    def test_zip_contains_manifest(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        with zipfile.ZipFile(output) as zf:
            assert MANIFEST_PATH in zf.namelist()

    def test_zip_contains_config(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        with zipfile.ZipFile(output) as zf:
            names = zf.namelist()
            assert "config.yaml" in names

    def test_manifest_has_correct_stats(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        _, manifest = create_backup(
            output_path=output, hermes_home=str(fake_hermes)
        )
        assert manifest.total_files > 0
        assert manifest.total_size_bytes > 0
        assert manifest.hostname != ""

    def test_manifest_uses_posix_paths(self, fake_hermes: Path, tmp_path: Path):
        """Backup manifest must use forward slashes (#4)."""
        output = tmp_path / "test-backup.zip"
        _, manifest = create_backup(
            output_path=output, hermes_home=str(fake_hermes)
        )
        for f in manifest.files:
            assert "\\" not in f, f"Non-POSIX path in manifest: {f}"

    def test_manifest_readable_from_zip(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        with zipfile.ZipFile(output) as zf:
            data = zf.read(MANIFEST_PATH)
            m = BackupManifest.from_bytes(data)
            assert m.hostname != ""
            assert m.total_files > 0

    def test_exclude_env_in_backup(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        create_backup(
            output_path=output, hermes_home=str(fake_hermes), exclude_env=True
        )

        with zipfile.ZipFile(output) as zf:
            assert ".env" not in zf.namelist()


class TestListBackups:
    def test_list_returns_manifest(self, fake_hermes: Path, tmp_path: Path):
        output = tmp_path / "test-backup.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        manifests = list_backups(output)
        assert len(manifests) == 1
        assert manifests[0].total_files > 0

    def test_list_empty_zip(self, tmp_path: Path):
        import zipfile

        empty_zip = tmp_path / "empty.zip"
        with zipfile.ZipFile(empty_zip, "w"):
            pass

        manifests = list_backups(empty_zip)
        assert len(manifests) == 0
