"""Manifest for Hermes backup archives."""

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass
class BackupManifest:
    """Metadata stored inside each backup zip as manifest.json."""

    version: str = "1.0.0"
    created_at: str = ""
    hostname: str = ""
    platform: str = ""
    hermes_home: str = ""
    files: list[str] = field(default_factory=list)
    total_size_bytes: int = 0
    total_files: int = 0

    def __post_init__(self) -> None:
        if not self.created_at:
            self.created_at = datetime.now(timezone.utc).isoformat()

    def to_json(self) -> str:
        """Serialize manifest to JSON string."""
        return json.dumps(asdict(self), indent=2, ensure_ascii=False)

    def to_bytes(self) -> bytes:
        """Serialize manifest to UTF-8 bytes for zip storage."""
        return self.to_json().encode("utf-8")

    @classmethod
    def from_json(cls, data: str) -> "BackupManifest":
        """Deserialize manifest from JSON string.

        Args:
            data: JSON string.

        Returns:
            BackupManifest instance.

        Raises:
            ValueError: If JSON is invalid or missing required fields.
        """
        try:
            parsed: dict[str, Any] = json.loads(data)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid manifest JSON: {e}") from e

        return cls(
            version=parsed.get("version", "1.0.0"),
            created_at=parsed.get("created_at", ""),
            hostname=parsed.get("hostname", ""),
            platform=parsed.get("platform", ""),
            hermes_home=parsed.get("hermes_home", ""),
            files=parsed.get("files", []),
            total_size_bytes=parsed.get("total_size_bytes", 0),
            total_files=parsed.get("total_files", 0),
        )

    @classmethod
    def from_bytes(cls, data: bytes) -> "BackupManifest":
        """Deserialize manifest from bytes."""
        return cls.from_json(data.decode("utf-8"))

    def summary(self) -> str:
        """Return a human-readable summary."""
        lines = [
            f"Backup created: {self.created_at}",
            f"Hostname:       {self.hostname}",
            f"Platform:       {self.platform}",
            f"Hermes home:    {self.hermes_home}",
            f"Total files:    {self.total_files}",
            f"Total size:     {self._format_size(self.total_size_bytes)}",
        ]
        return "\n".join(lines)

    @staticmethod
    def _format_size(size_bytes: int) -> str:
        """Format bytes as human-readable size."""
        for unit in ("B", "KB", "MB", "GB"):
            if size_bytes < 1024:
                return f"{size_bytes:.1f} {unit}"
            size_bytes //= 1024  # type: ignore[assignment]
        return f"{size_bytes} TB"
