"""Tests for constants module."""

from pathlib import Path

from hermes_sync.constants import (
    CRITICAL_FILES,
    INCLUDED_DIRS,
    should_include_file,
)


class TestCriticalFiles:
    def test_config_yaml_included(self):
        assert should_include_file(Path("config.yaml"))

    def test_env_included(self):
        assert should_include_file(Path(".env"))

    def test_soul_md_included(self):
        assert should_include_file(Path("SOUL.md"))

    def test_auth_json_included(self):
        assert should_include_file(Path("auth.json"))

    def test_channel_directory_included(self):
        assert should_include_file(Path("channel_directory.json"))


class TestExcludedDirs:
    def test_hermes_agent_excluded(self):
        assert not should_include_file(Path("hermes-agent/package.json"))

    def test_state_db_excluded(self):
        assert not should_include_file(Path("state.db"))

    def test_sessions_excluded(self):
        assert not should_include_file(Path("sessions/session.json"))

    def test_logs_excluded(self):
        assert not should_include_file(Path("logs/agent.log"))

    def test_cache_excluded(self):
        assert not should_include_file(Path("cache/something"))

    def test_sandboxes_excluded(self):
        assert not should_include_file(Path("sandboxes/test/run.py"))


class TestExcludedFiles:
    def test_lock_files_excluded(self):
        assert not should_include_file(Path("gateway.lock"))

    def test_pid_files_excluded(self):
        assert not should_include_file(Path("gateway.pid"))

    def test_log_files_excluded(self):
        assert not should_include_file(Path("interrupt_debug.log"))

    def test_db_files_excluded(self):
        assert not should_include_file(Path("kanban.db"))
        assert not should_include_file(Path("kanban.db-shm"))
        assert not should_include_file(Path("kanban.db-wal"))

    def test_gateway_state_excluded(self):
        assert not should_include_file(Path("gateway_state.json"))

    def test_processes_json_excluded(self):
        assert not should_include_file(Path("processes.json"))

    def test_models_dev_cache_excluded(self):
        assert not should_include_file(Path("models_dev_cache.json"))


class TestIncludedDirs:
    def test_skill_file_included(self):
        assert should_include_file(Path("skills/software-development/plan/SKILL.md"))

    def test_skill_usage_excluded(self):
        assert not should_include_file(Path("skills/.usage.json"))

    def test_skill_bundled_manifest_excluded(self):
        assert not should_include_file(Path("skills/.bundled_manifest"))

    def test_skill_archive_excluded(self):
        assert not should_include_file(Path("skills/.archive/old/SKILL.md"))

    def test_skill_hub_excluded(self):
        assert not should_include_file(Path("skills/.hub/cache/item"))

    def test_memory_file_included(self):
        assert should_include_file(Path("memories/MEMORY.md"))

    def test_memory_lock_excluded(self):
        assert not should_include_file(Path("memories/MEMORY.md.lock"))

    def test_plugin_file_included(self):
        assert should_include_file(Path("plugins/my-plugin/config.json"))

    def test_plugin_lock_excluded(self):
        assert not should_include_file(Path("plugins/my-plugin/lock.lock"))

    def test_cron_jobs_included(self):
        assert should_include_file(Path("cron/jobs.json"))

    def test_cron_tick_lock_excluded(self):
        assert not should_include_file(Path("cron/.tick.lock"))

    def test_cron_output_excluded(self):
        assert not should_include_file(Path("cron/output/job-123.txt"))

    def test_hooks_included(self):
        assert should_include_file(Path("hooks/pre-commit.sh"))

    def test_profiles_included(self):
        assert should_include_file(Path("profiles/dev/config.yaml"))


class TestEdgeCases:
    def test_unknown_root_file_excluded(self):
        """Files at root that aren't in CRITICAL_FILES should be excluded."""
        assert not should_include_file(Path("random_file.txt"))

    def test_unknown_dir_excluded(self):
        """Files in unknown directories should be excluded."""
        assert not should_include_file(Path("unknown_dir/file.txt"))

    def test_empty_parts_excluded(self):
        """Empty path should be excluded."""
        assert not should_include_file(Path(""))
