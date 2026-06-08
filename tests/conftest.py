"""Shared test fixtures."""

from pathlib import Path

import pytest


@pytest.fixture
def fake_hermes(tmp_path: Path) -> Path:
    """Create a minimal fake Hermes home directory for testing."""
    home = tmp_path / ".hermes"
    home.mkdir()

    # Critical files
    (home / "config.yaml").write_text("model:\n  default: test-model\n")
    (home / ".env").write_text("API_KEY=test-key\n")
    (home / "SOUL.md").write_text("# Test Soul\nYou are a test assistant.")
    (home / "auth.json").write_text('{"token": "test"}')
    (home / "channel_directory.json").write_text("{}")

    # Skills directory
    skills = home / "skills" / "test-category" / "test-skill"
    skills.mkdir(parents=True)
    (skills / "SKILL.md").write_text("---\nname: test-skill\n---\n# Test Skill")

    # Skills metadata (should be excluded)
    (home / "skills" / ".usage.json").write_text("{}")
    (home / "skills" / ".bundled_manifest").write_text("[]")
    (home / "skills" / ".curator_state").write_text("{}")

    # Skills archive (should be excluded)
    archive = home / "skills" / ".archive" / "old"
    archive.mkdir(parents=True)
    (archive / "SKILL.md").write_text("old skill")

    # Skills hub (should be excluded)
    hub = home / "skills" / ".hub" / "cache"
    hub.mkdir(parents=True)
    (hub / "item").write_text("cached")

    # Memories
    memories = home / "memories"
    memories.mkdir()
    (memories / "MEMORY.md").write_text("# Memory\nTest memory content.")
    (memories / "USER.md").write_text("# User\nTest user profile.")
    (memories / "MEMORY.md.lock").write_text("")

    # Plugins
    plugins = home / "plugins" / "test-plugin"
    plugins.mkdir(parents=True)
    (plugins / "config.json").write_text("{}")

    # Cron
    cron = home / "cron"
    cron.mkdir()
    (cron / "jobs.json").write_text("[]")
    (cron / ".tick.lock").write_text("")
    cron_output = cron / "output"
    cron_output.mkdir()
    (cron_output / "job-123.txt").write_text("output")

    # Hooks
    hooks = home / "hooks"
    hooks.mkdir()
    (hooks / "pre-commit.sh").write_text("#!/bin/bash\necho hook")

    # Files that should be excluded
    (home / "state.db").write_text("")
    (home / "state.db-shm").write_text("")
    (home / "state.db-wal").write_text("")
    (home / "kanban.db").write_text("")

    # Excluded directories
    logs = home / "logs"
    logs.mkdir()
    (logs / "agent.log").write_text("log entry")

    sessions = home / "sessions"
    sessions.mkdir()
    (sessions / "session.json").write_text("{}")

    cache = home / "cache"
    cache.mkdir()
    (cache / "cached_item").write_text("")

    hermes_agent = home / "hermes-agent"
    hermes_agent.mkdir()
    (hermes_agent / "package.json").write_text("{}")

    # Lock/pid files
    (home / "gateway.lock").write_text("")
    (home / "gateway.pid").write_text("1234")
    (home / "gateway_state.json").write_text("{}")
    (home / "processes.json").write_text("{}")
    (home / "models_dev_cache.json").write_text("{}")
    (home / "interrupt_debug.log").write_text("")

    return home
