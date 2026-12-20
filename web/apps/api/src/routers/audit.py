import json

from fastapi import APIRouter, Depends

from services.auth import CurrentUser, get_current_user
from services.mock_store import store
from services.project_access import require_owned_project
from services.storage_guard import safe_join

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/{project_id}/events")
def list_events(project_id: str, user: CurrentUser = Depends(get_current_user)) -> list[dict]:
    require_owned_project(project_id, user.id)
    root = store.project_roots.get(project_id)
    if root is None:
        return []
    path = safe_join(root, "audit", "events.jsonl")
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
