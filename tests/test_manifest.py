"""Tests for manifest module."""

import json

import pytest

from hermes_sync.manifest import BackupManifest


class TestManifestSerialization:
    def test_to_json_roundtrip(self):
        original = BackupManifest(
            hostname="test-host",
            platform="linux",
            hermes_home="/home/user/.hermes",
            files=["config.yaml", "skills/test/SKILL.md"],
            total_size_bytes=1024,
            total_files=2,
        )
        json_str = original.to_json()
        restored = BackupManifest.from_json(json_str)

        assert restored.hostname == original.hostname
        assert restored.platform == original.platform
        assert restored.hermes_home == original.hermes_home
        assert restored.files == original.files
        assert restored.total_size_bytes == original.total_size_bytes
        assert restored.total_files == original.total_files

    def test_to_bytes_roundtrip(self):
        original = BackupManifest(hostname="test-host", platform="linux")
        data = original.to_bytes()
        restored = BackupManifest.from_bytes(data)
        assert restored.hostname == "test-host"

    def test_auto_created_at(self):
        m = BackupManifest()
        assert m.created_at != ""
        assert "T" in m.created_at  # ISO format

    def test_from_json_invalid(self):
        with pytest.raises(ValueError, match="Invalid manifest JSON"):
            BackupManifest.from_json("not json")

    def test_from_json_missing_fields(self):
        """Should handle missing fields with defaults."""
        m = BackupManifest.from_json("{}")
        assert m.version == "1.0.0"
        assert m.hostname == ""
        assert m.files == []

    def test_summary_contains_info(self):
        m = BackupManifest(
            hostname="my-pc",
            platform="linux",
            hermes_home="/home/user/.hermes",
            total_files=42,
            total_size_bytes=1048576,
        )
        summary = m.summary()
        assert "my-pc" in summary
        assert "linux" in summary
        assert "42" in summary
        assert "1.0 MB" in summary

    def test_format_size_1536_bytes(self):
        """1536 bytes should show as 1.5 KB, not 1.0 KB (#11)."""
        assert BackupManifest._format_size(1536) == "1.5 KB"

    def test_format_size_bytes(self):
        assert BackupManifest._format_size(500) == "500.0 B"

    def test_format_size_kb(self):
        assert BackupManifest._format_size(2048) == "2.0 KB"

    def test_format_size_mb(self):
        assert BackupManifest._format_size(1048576) == "1.0 MB"
