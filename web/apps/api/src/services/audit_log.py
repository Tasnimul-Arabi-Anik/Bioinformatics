from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from services.storage_guard import safe_join


def append_event(project_root: Path, event_type: str, user_id: str, payload: dict) -> dict:
    event = {
        "event_type": event_type,
        "user_id": user_id,
        "payload": payload,
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    path = safe_join(project_root, "audit", "events.jsonl")
    with path.open("a") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")
    return event
