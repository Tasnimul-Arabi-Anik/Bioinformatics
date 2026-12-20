from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException

from schemas.pipeline import MockRunCreate, PipelineRunSummary
from services.auth import CurrentUser, get_current_user
from services.audit_log import append_event
from services.mock_store import store
from services.project_access import require_owned_project
from services.route_registry import get_route, list_supported_routes

router = APIRouter(prefix="/pipeline", tags=["pipeline"])


@router.get("/routes")
def routes(user: CurrentUser = Depends(get_current_user)) -> list[dict]:
    return list_supported_routes()


@router.post("/mock-runs", response_model=PipelineRunSummary)
def queue_mock_run(payload: MockRunCreate, user: CurrentUser = Depends(get_current_user)) -> PipelineRunSummary:
    require_owned_project(payload.project_id, user.id)
    route = get_route(payload.route)
    if route is None:
        raise HTTPException(status_code=400, detail="Unsupported route")
    run_id = f"run_mock_{uuid4().hex[:10]}"
    run = {"id": run_id, "project_id": payload.project_id, "route": payload.route, "status": "mock_complete", "command_manifest_path": None, "run_manifest_path": None}
    store.runs[run_id] = run
    project_root = store.project_roots.get(payload.project_id)
    if project_root:
        append_event(project_root, "pipeline.mock_run_queued", user.id, {"run_id": run_id, "route": payload.route})
    return PipelineRunSummary(**run)


@router.get("/runs/{run_id}", response_model=PipelineRunSummary)
def get_run(run_id: str, user: CurrentUser = Depends(get_current_user)) -> PipelineRunSummary:
    run = store.runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    try:
        require_owned_project(run["project_id"], user.id)
    except HTTPException as exc:
        raise HTTPException(status_code=404, detail="Run not found") from exc
    return PipelineRunSummary(**run)
