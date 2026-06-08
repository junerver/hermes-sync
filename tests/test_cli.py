"""Tests for CLI module."""

from pathlib import Path

from click.testing import CliRunner

from hermes_sync.cli import main


class TestCLI:
    def test_version(self):
        runner = CliRunner()
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "0.1.0" in result.output

    def test_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "backup" in result.output
        assert "restore" in result.output
        assert "list" in result.output

    def test_backup_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["backup", "--help"])
        assert result.exit_code == 0
        assert "--exclude-env" in result.output
        assert "--exclude-auth" in result.output

    def test_restore_help(self):
        runner = CliRunner()
        result = runner.invoke(main, ["restore", "--help"])
        assert result.exit_code == 0
        assert "--dry-run" in result.output

    def test_backup_creates_zip(self, fake_hermes: Path, tmp_path: Path):
        runner = CliRunner()
        output = tmp_path / "cli-backup.zip"
        result = runner.invoke(
            main,
            ["backup", "-o", str(output), "--hermes-home", str(fake_hermes)],
        )
        assert result.exit_code == 0
        assert output.exists()
        assert "successfully" in result.output.lower()

    def test_backup_exclude_env(self, fake_hermes: Path, tmp_path: Path):
        import zipfile

        runner = CliRunner()
        output = tmp_path / "cli-backup.zip"
        result = runner.invoke(
            main,
            [
                "backup",
                "-o",
                str(output),
                "--hermes-home",
                str(fake_hermes),
                "--exclude-env",
            ],
        )
        assert result.exit_code == 0
        with zipfile.ZipFile(output) as zf:
            assert ".env" not in zf.namelist()

    def test_list_shows_manifest(self, fake_hermes: Path, tmp_path: Path):
        from hermes_sync.backup import create_backup

        output = tmp_path / "list-test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        runner = CliRunner()
        result = runner.invoke(main, ["list", str(output)])
        assert result.exit_code == 0
        assert "linux" in result.output
        assert "Backups in Archive" in result.output

    def test_list_nonexistent_file(self):
        runner = CliRunner()
        result = runner.invoke(main, ["list", "/nonexistent/file.zip"])
        assert result.exit_code != 0

    def test_restore_dry_run(self, fake_hermes: Path, tmp_path: Path):
        from hermes_sync.backup import create_backup

        output = tmp_path / "restore-test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "target"
        (target / ".hermes").mkdir(parents=True)

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "restore",
                str(output),
                "--hermes-home",
                str(target / ".hermes"),
                "--dry-run",
            ],
        )
        assert result.exit_code == 0
        assert "Dry run" in result.output

    def test_restore_with_yes(self, fake_hermes: Path, tmp_path: Path):
        from hermes_sync.backup import create_backup

        output = tmp_path / "restore-test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "target"
        (target / ".hermes").mkdir(parents=True)

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "restore",
                str(output),
                "--hermes-home",
                str(target / ".hermes"),
                "--yes",
            ],
        )
        assert result.exit_code == 0
        assert "completed" in result.output.lower()
        assert (target / ".hermes" / "config.yaml").exists()

    def test_restore_shows_safety_backup_path(
        self, fake_hermes: Path, tmp_path: Path
    ):
        """Restore CLI should show the pre-restore backup path."""
        from hermes_sync.backup import create_backup

        output = tmp_path / "restore-test.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        target = tmp_path / "target"
        (target / ".hermes").mkdir(parents=True)
        (target / ".hermes" / "config.yaml").write_text("old")

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "restore",
                str(output),
                "--hermes-home",
                str(target / ".hermes"),
                "--yes",
            ],
        )
        assert result.exit_code == 0
        assert "Safety backup" in result.output

    def test_restore_rejects_malicious_archive(
        self, fake_hermes: Path, tmp_path: Path
    ):
        """Restore CLI should reject archive with path traversal."""
        from hermes_sync.backup import create_backup

        output = tmp_path / "malicious.zip"
        create_backup(output_path=output, hermes_home=str(fake_hermes))

        # Tamper manifest
        from tests.test_restore import _tamper_manifest

        _tamper_manifest(output, ["../outside.txt"])

        target = tmp_path / "target"
        (target / ".hermes").mkdir(parents=True)

        runner = CliRunner()
        result = runner.invoke(
            main,
            [
                "restore",
                str(output),
                "--hermes-home",
                str(target / ".hermes"),
                "--yes",
            ],
        )
        assert result.exit_code != 0
