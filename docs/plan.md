# Hermes Sync Tool - Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Build a cross-platform CLI tool that backs up and restores Hermes Agent configuration, skills, memories, plugins, and cron jobs across multiple machines.

**Architecture:** Single Python package with `backup` and `restore` commands. Uses `zipfile` for archive creation, `pathlib` for cross-platform paths, `rich` for terminal UI (progress bars, tables, prompts). No external runtime dependencies beyond stdlib + rich.

**Tech Stack:** Python 3.13+, uv package manager, click (CLI framework), rich (terminal UI), pytest (testing)

---

## Project Structure

```
hermes_migration_backup/
├── pyproject.toml              # Project config, dependencies, entry points
├── README.md                   # Usage documentation
├── src/
│   └── hermes_sync/
│       ├── __init__.py         # Package init, version
│       ├── cli.py              # Click CLI entry point (backup/restore/list)
│       ├── backup.py           # Backup logic: scan → collect → zip
│       ├── restore.py          # Restore logic: unzip → validate → apply
│       ├── manifest.py         # Manifest (manifest.json) read/write inside zip
│       ├── detector.py         # Detect Hermes home dir & platform
│       └── constants.py        # File/dir inclusion/exclusion rules
└── tests/
    ├── __init__.py
    ├── conftest.py             # Shared fixtures (fake hermes dir)
    ├── test_detector.py        # Detector tests
    ├── test_constants.py       # Constants/rules tests
    ├── test_manifest.py        # Manifest serialization tests
    ├── test_backup.py          # Backup integration tests
    ├── test_restore.py         # Restore integration tests
    └── test_cli.py             # CLI integration tests
```

## What to Backup (Inclusion Rules)

### Critical Files (always include)
| Path | Description |
|------|-------------|
| `config.yaml` | Main configuration (providers, models, toolsets) |
| `.env` | Environment variables (API keys, secrets) |
| `SOUL.md` | Agent personality definition |
| `auth.json` | Auth tokens for connected platforms |
| `channel_directory.json` | Channel/chat configuration |

### Critical Directories (include contents)
| Path | Description | Exclusions |
|------|-------------|------------|
| `skills/` | All skill definitions | `.usage.json`, `.usage.json.lock`, `.bundled_manifest`, `.curator_state`, `.archive/`, `.hub/`, `.curator_backups/` |
| `memories/` | Persistent memories | `*.lock` files |
| `plugins/` | Installed plugins | `*.lock` files |
| `hooks/` | Custom hooks | (none) |
| `cron/` | Cron job definitions | `.tick.lock`, `output/` subdir |
| `profiles/` | Named profile configs | (none, if exists) |

### Always Excluded
| Path | Reason |
|------|--------|
| `hermes-agent/` | Installed tool code (not user config) |
| `state.db*` | Session state (transient) |
| `sessions/` | Session data (transient, large) |
| `logs/` | Log files (regenerable) |
| `cache/` | Cache (regenerable) |
| `image_cache/` | Image cache |
| `audio_cache/` | Audio cache |
| `images/` | Temporary images |
| `pastes/` | Temporary pastes |
| `sandboxes/` | Sandbox environments |
| `checkpoints/` | Checkpoint data |
| `state-snapshots/` | State snapshots |
| `lsp/` | LSP cache |
| `*.lock` | Lock files |
| `*.pid` | Process IDs |
| `gateway_state.json` | Runtime state |
| `gateway.lock` | Runtime lock |
| `processes.json` | Runtime process list |
| `models_dev_cache.json` | Model cache (~2MB, regenerable) |
| `*.log*` | Any log files |
| `.hermes_history` | Command history |
| `.skills_prompt_snapshot.json` | Prompt cache |

## Manifest Format

Each backup zip contains a `manifest.json` at the root:

```json
{
  "version": "1.0.0",
  "created_at": "2026-06-08T16:00:00+08:00",
  "hostname": "desktop-pc",
  "platform": "linux",
  "hermes_home": "/home/user/.hermes",
  "hermes_version": "2026.6.5",
  "items": {
    "files": ["config.yaml", ".env", "SOUL.md", ...],
    "directories": ["skills/", "memories/", "plugins/", ...]
  },
  "total_size_bytes": 1048576,
  "total_files": 142
}
```

## CLI Interface

```bash
# Backup current Hermes to a zip
hermes-sync backup [--output <path>] [--exclude-env] [--exclude-auth]

# List backups in a zip archive
hermes-sync list <archive.zip>

# Restore from a backup zip
hermes-sync restore <archive.zip> [--select] [--dry-run] [--force]

# Show version
hermes-sync --version
```

### Options Detail

**backup:**
- `--output, -o`: Output path for the zip file. Default: `hermes-backup-<hostname>-<timestamp>.zip` in current dir
- `--exclude-env`: Skip `.env` file (for sharing without secrets)
- `--exclude-auth`: Skip `auth.json` (for sharing without auth tokens)
- `--hermes-home`: Override Hermes home directory detection

**list:**
- Shows manifest info for each backup in the archive
- If multiple backups exist, shows a table

**restore:**
- `--select`: Interactive selection if archive contains multiple backups
- `--dry-run`: Show what would be restored without writing
- `--force`: Overwrite without confirmation prompt
- `--hermes-home`: Override target Hermes home directory

## Task Breakdown

### Task 1: Project Setup
**Objective:** Configure pyproject.toml with dependencies and entry points

**Files:**
- Modify: `pyproject.toml`
- Create: `src/hermes_sync/__init__.py`
- Create: `.gitignore` (update existing)

**Dependencies:**
- `click>=8.0` - CLI framework
- `rich>=13.0` - Terminal UI (tables, progress, prompts)
- `pytest>=8.0` - Testing (dev)
- `pytest-cov` - Coverage (dev)

**Entry point:**
```toml
[project.scripts]
hermes-sync = "hermes_sync.cli:main"
```

### Task 2: Constants Module
**Objective:** Define inclusion/exclusion rules as data structures

**Files:**
- Create: `src/hermes_sync/constants.py`
- Create: `tests/test_constants.py`

### Task 3: Detector Module
**Objective:** Auto-detect Hermes home directory across platforms

**Files:**
- Create: `src/hermes_sync/detector.py`
- Create: `tests/test_detector.py`

**Detection logic:**
1. Check `HERMES_HOME` env var
2. Check `~/.hermes` (default)
3. On Windows: also check `%USERPROFILE%\.hermes`
4. Raise clear error if not found

### Task 4: Manifest Module
**Objective:** Create/read manifest.json for backup archives

**Files:**
- Create: `src/hermes_sync/manifest.py`
- Create: `tests/test_manifest.py`

### Task 5: Backup Module
**Objective:** Scan Hermes dir, collect files, create zip archive

**Files:**
- Create: `src/hermes_sync/backup.py`
- Create: `tests/test_backup.py`
- Create: `tests/conftest.py` (fake hermes dir fixture)

**Flow:**
1. Detect Hermes home
2. Scan for files matching inclusion rules
3. Apply exclusion filters
4. Create zip with manifest.json + collected files
5. Return backup stats

### Task 6: Restore Module
**Objective:** Read zip, validate, extract to Hermes home

**Files:**
- Create: `src/hermes_sync/restore.py`
- Create: `tests/test_restore.py`

**Flow:**
1. Open zip, read manifest
2. Validate manifest integrity
3. (Optional) Show diff of what will change
4. Backup current config before restore (safety)
5. Extract files to Hermes home
6. Report results

### Task 7: CLI Module
**Objective:** Wire up click CLI with all commands

**Files:**
- Create: `src/hermes_sync/cli.py`
- Create: `tests/test_cli.py`
- Delete: `main.py` (uv template, not needed)

### Task 8: README & Polish
**Objective:** Write usage docs, add --version, final cleanup

**Files:**
- Modify: `README.md`

---

## Edge Cases & Pitfalls

1. **Symlinks in skills/:** Use `follow_links=False` in `Path.rglob()` to avoid cycles
2. **Large files:** `models_dev_cache.json` is 2MB+, always exclude
3. **File permissions:** Store permission info in manifest for Unix restore
4. **Windows paths:** Use `pathlib.Path` everywhere, never string concatenation
5. **Existing files on restore:** Always prompt unless `--force`
6. **Partial restore failure:** Use atomic pattern - extract to temp dir first, then move
7. **Zip path separators:** Always use `/` in zip (ZipFile default), convert on extract
8. **Empty directories:** `zipfile` doesn't store dirs, ensure they're created on restore
9. **`.env` contains secrets:** Default to including, but provide `--exclude-env` flag
10. **Concurrent access:** Don't backup if Hermes gateway is running (check lock files)
