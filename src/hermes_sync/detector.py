"""Detect Hermes home directory across platforms."""

import os
import platform
from pathlib import Path


class HermesNotFoundError(Exception):
    """Raised when Hermes home directory cannot be found."""


def detect_hermes_home(override: str | None = None) -> Path:
    """Detect the Hermes home directory.

    Detection order:
    1. Explicit override parameter
    2. HERMES_HOME environment variable
    3. ~/.hermes (default)

    Args:
        override: Explicit path to use instead of auto-detection.

    Returns:
        Resolved Path to the Hermes home directory.

    Raises:
        HermesNotFoundError: If no valid Hermes home is found.
    """
    candidates: list[Path] = []

    if override:
        candidates.append(Path(override))

    env_home = os.environ.get("HERMES_HOME")
    if env_home:
        candidates.append(Path(env_home))

    # Default location
    candidates.append(Path.home() / ".hermes")

    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved.is_dir():
            return resolved

    raise HermesNotFoundError(
        f"Hermes home directory not found. Searched: "
        + ", ".join(str(c) for c in candidates)
        + "\nSet HERMES_HOME env var or use --hermes-home flag."
    )


def get_platform_name() -> str:
    """Get a human-readable platform name.

    Returns:
        Platform string: 'linux', 'macos', 'windows', or the raw system name.
    """
    system = platform.system().lower()
    if system == "darwin":
        return "macos"
    return system


def get_hostname() -> str:
    """Get the machine hostname.

    Returns:
        Hostname string with special chars replaced.
    """
    import socket

    hostname = socket.gethostname()
    # Sanitize for use in filenames
    return "".join(c if c.isalnum() or c in "-_" else "-" for c in hostname)
