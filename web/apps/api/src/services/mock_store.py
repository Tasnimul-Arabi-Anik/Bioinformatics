from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass
class Store:
    projects: dict[str, dict] = field(default_factory=dict)
    runs: dict[str, dict] = field(default_factory=dict)
    project_roots: dict[str, Path] = field(default_factory=dict)

    def now(self) -> str:
        return datetime.now(timezone.utc).isoformat(timespec="seconds")


store = Store()
