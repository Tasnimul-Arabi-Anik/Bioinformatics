from pathlib import Path
import os

from fastapi import APIRouter, Depends, HTTPException

from schemas.project import ProjectCreate, ProjectSummary
from services.audit_log import append_event
from services.auth import CurrentUser, get_current_user
from services.mock_store import store
from services.project_access import require_owned_project
from services.storage_guard import create_project_layout

router = APIRouter(prefix="/projects", tags=["projects"])


def projects_root() -> Path:
    return Path(os.environ.get("BIOWEB_PROJECTS_ROOT", "/mnt/storage/projects"))


@router.post("", response_model=ProjectSummary)
def create_project(payload: ProjectCreate, user: CurrentUser = Depends(get_current_user)) -> ProjectSummary:
    try:
        storage = create_project_layout(projects_root(), user.id, payload.title, payload.slug)
    except FileExistsError as exc:
        raise HTTPException(status_code=409, detail="Project path already exists") from exc
    project = {
        "id": storage.project_id,
        "title": payload.title,
        "slug": storage.slug,
        "domain": payload.domain,
        "status": "planning",
        "storage_path": str(storage.root),
        "owner_user_id": user.id,
    }
    store.projects[storage.project_id] = project
    store.project_roots[storage.project_id] = storage.root
    append_event(storage.root, "project.created", user.id, {"project_id": storage.project_id, "domain": payload.domain})
    return ProjectSummary(**project)


@router.get("", response_model=list[ProjectSummary])
def list_projects(user: CurrentUser = Depends(get_current_user)) -> list[ProjectSummary]:
    return [ProjectSummary(**project) for project in store.projects.values() if project.get("owner_user_id") == user.id]


@router.get("/{project_id}", response_model=ProjectSummary)
def get_project(project_id: str, user: CurrentUser = Depends(get_current_user)) -> ProjectSummary:
    project = require_owned_project(project_id, user.id)
    return ProjectSummary(**project)
