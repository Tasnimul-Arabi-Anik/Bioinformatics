from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from schemas.input import InputFileRecord, InputRegisterRequest
from services.audit_log import append_event
from services.auth import CurrentUser, get_current_user
from services.input_registry import InputRegistrationError, list_input_records, register_input_metadata, write_uploaded_file
from services.mock_store import store
from services.project_access import require_owned_project

router = APIRouter(prefix="/storage", tags=["storage"])


def _project_root_or_404(project_id: str):
    root = store.project_roots.get(project_id)
    if root is None:
        raise HTTPException(status_code=404, detail="Project storage not found")
    return root


@router.get("/{project_id}/inputs", response_model=list[InputFileRecord])
def list_inputs(project_id: str, user: CurrentUser = Depends(get_current_user)) -> list[InputFileRecord]:
    require_owned_project(project_id, user.id)
    root = _project_root_or_404(project_id)
    return [InputFileRecord(**record) for record in list_input_records(root)]


@router.post("/{project_id}/inputs/register", response_model=InputFileRecord)
def register_input(project_id: str, payload: InputRegisterRequest, user: CurrentUser = Depends(get_current_user)) -> InputFileRecord:
    require_owned_project(project_id, user.id)
    root = _project_root_or_404(project_id)
    try:
        record = register_input_metadata(
            root,
            user.id,
            payload.original_filename,
            payload.file_kind,
            payload.size_bytes,
            payload.checksum_sha256,
            payload.storage_mode,
            payload.source_uri,
        )
    except InputRegistrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    append_event(root, "storage.input_registered", user.id, {"input_id": record["id"], "file_kind": record["file_kind"], "storage_mode": record["storage_mode"]})
    return InputFileRecord(**record)


@router.post("/{project_id}/inputs/upload", response_model=InputFileRecord)
def upload_input(
    project_id: str,
    file_kind: str = Form(default="other"),
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
) -> InputFileRecord:
    require_owned_project(project_id, user.id)
    root = _project_root_or_404(project_id)
    try:
        record = write_uploaded_file(root, user.id, file.filename or "upload.bin", file_kind, file.file)
    except InputRegistrationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    append_event(root, "storage.input_uploaded", user.id, {"input_id": record["id"], "file_kind": record["file_kind"], "size_bytes": record["size_bytes"]})
    return InputFileRecord(**record)
