"""Tests for detector module."""

import os
from pathlib import Path
from unittest.mock import patch

import pytest

from hermes_sync.detector import (
    HermesNotFoundError,
    detect_hermes_home,
    get_hostname,
    get_platform_name,
)


class TestDetectHermesHome:
    def test_explicit_override(self, fake_hermes: Path):
        result = detect_hermes_home(str(fake_hermes))
        assert result == fake_hermes

    def test_env_variable(self, fake_hermes: Path):
        with patch.dict(os.environ, {"HERMES_HOME": str(fake_hermes)}):
            result = detect_hermes_home()
            assert result == fake_hermes

    def test_override_takes_precedence(self, fake_hermes: Path, tmp_path: Path):
        other = tmp_path / "other_hermes"
        other.mkdir()
        with patch.dict(os.environ, {"HERMES_HOME": str(other)}):
            result = detect_hermes_home(str(fake_hermes))
            assert result == fake_hermes

    def test_not_found_raises(self, tmp_path: Path):
        """When all candidates point to nonexistent dirs, should raise."""
        nonexistent = str(tmp_path / "nonexistent" / ".hermes")
        # Patch Path.home() to return a tmp dir without .hermes
        empty_home = tmp_path / "empty_user_home"
        empty_home.mkdir()
        with (
            patch.dict(os.environ, {"HERMES_HOME": nonexistent}, clear=False),
            patch("pathlib.Path.home", return_value=empty_home),
        ):
            with pytest.raises(HermesNotFoundError):
                detect_hermes_home(nonexistent)


class TestGetPlatformName:
    def test_returns_string(self):
        result = get_platform_name()
        assert isinstance(result, str)
        assert result in ("linux", "macos", "windows", "darwin", "java", "freebsd")


class TestGetHostname:
    def test_returns_string(self):
        result = get_hostname()
        assert isinstance(result, str)
        assert len(result) > 0

    def test_no_special_chars(self):
        result = get_hostname()
        for c in result:
            assert c.isalnum() or c in "-_", f"Unexpected char: {c}"
