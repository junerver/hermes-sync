"""Inclusion and exclusion rules for Hermes backup."""

from pathlib import Path

# ── Critical files to always include ──────────────────────────
CRITICAL_FILES: list[str] = [
    "config.yaml",
    ".env",
    "SOUL.md",
    "auth.json",
    "channel_directory.json",
    "knowledge-base.md",
]

# ── Directories to include (with their exclusions) ────────────
INCLUDED_DIRS: dict[str, list[str]] = {
    "skills": [
        ".usage.json",
        ".usage.json.lock",
        ".bundled_manifest",
        ".curator_state",
        ".archive/**",
        ".hub/**",
        ".curator_backups/**",
    ],
    "memories": [
        "*.lock",
    ],
    "plugins": [
        "*.lock",
    ],
    "hooks": [],
    "cron": [
        ".tick.lock",
        "output/**",
    ],
    "scripts": [],
    "assets": [],
    "config": [
        "*.log",
        "*.log.*",
    ],
    "profiles": [],
}

# ── Top-level dirs to always exclude ──────────────────────────
EXCLUDED_DIRS: set[str] = {
    "hermes-agent",
    "state-snapshots",
    "sandboxes",
    "checkpoints",
    "lsp",
    "sessions",
    "logs",
    "cache",
    "image_cache",
    "audio_cache",
    "images",
    "pastes",
    "whatsapp",
}

# ── File patterns to always exclude ──────────────────────────
EXCLUDED_FILE_PATTERNS: list[str] = [
    "*.lock",
    "*.pid",
    "*.log",
    "*.log.*",
    "*.db",
    "*.db-shm",
    "*.db-wal",
    "gateway_state.json",
    "gateway.lock",
    "processes.json",
    "models_dev_cache.json",
    "ollama_cloud_models_cache.json",
    "interrupt_debug.log",
    ".hermes_history",
    ".skills_prompt_snapshot.json",
    ".update_check",
]


def should_include_file(rel_path: Path) -> bool:
    """Check if a file (by relative path from hermes home) should be included."""
    parts = rel_path.parts
    if not parts:
        return False

    top_dir = parts[0]

    # Check if it's a critical file at root level
    if len(parts) == 1 and parts[0] in CRITICAL_FILES:
        return True

    # Check if it's in an excluded top-level directory
    if top_dir in EXCLUDED_DIRS:
        return False

    # Check if it's in an included directory
    if top_dir in INCLUDED_DIRS:
        return not _matches_any_exclusion(rel_path, INCLUDED_DIRS[top_dir])

    # Check against global excluded file patterns
    if _matches_glob_patterns(rel_path.name, EXCLUDED_FILE_PATTERNS):
        return False

    return False  # Not explicitly included → exclude


def _matches_any_exclusion(rel_path: Path, exclusion_patterns: list[str]) -> bool:
    """Check if a relative path matches any exclusion pattern."""
    for pattern in exclusion_patterns:
        if _matches_exclusion(rel_path, pattern):
            return True
    return False


def _matches_exclusion(rel_path: Path, pattern: str) -> bool:
    """Match a relative path against an exclusion pattern.

    Supports:
    - 'filename.ext' — matches file name only
    - '*.ext' — glob on file name
    - 'subdir/**' — matches anything under 'subdir/'
    """
    rel_str = str(rel_path)
    parts = rel_path.parts

    if "**" in pattern:
        # Pattern like '.archive/**' or 'output/**'
        prefix = pattern.split("**")[0].rstrip("/")
        # Check if any part of the path starts with the prefix
        for i, part in enumerate(parts[:-1]):  # Exclude filename
            if part == prefix:
                return True
        # Also check full path prefix
        if rel_str.startswith(prefix + "/") or rel_str.startswith(prefix + "\\"):
            return True
        return False

    # Simple pattern: match against filename or path parts
    # Check if filename matches
    if Path(parts[-1]).match(pattern):
        return True
    # Check if any path component matches (for things like .usage.json)
    for part in parts:
        if Path(part).match(pattern):
            return True

    return False


def _matches_glob_patterns(filename: str, patterns: list[str]) -> bool:
    """Check if filename matches any of the glob patterns."""
    for pattern in patterns:
        if Path(filename).match(pattern):
            return True
    return False
