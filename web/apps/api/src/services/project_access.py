from fastapi import HTTPException

from services.mock_store import store


def require_owned_project(project_id: str, user_id: str) -> dict:
    project = store.projects.get(project_id)
    if not project or project.get("owner_user_id") != user_id:
        raise HTTPException(status_code=404, detail="Project not found")
    return project
