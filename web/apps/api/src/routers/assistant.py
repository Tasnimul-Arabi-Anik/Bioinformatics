from fastapi import APIRouter, Depends

from schemas.chat import ChatRequest, ChatResponse
from services.audit_log import append_event
from services.auth import CurrentUser, get_current_user
from services.mock_store import store
from services.project_access import require_owned_project

router = APIRouter(prefix="/assistant", tags=["assistant"])


@router.post("/mock-chat", response_model=ChatResponse)
def mock_chat(payload: ChatRequest, user: CurrentUser = Depends(get_current_user)) -> ChatResponse:
    require_owned_project(payload.project_id, user.id)
    project_root = store.project_roots.get(payload.project_id)
    if project_root:
        append_event(project_root, "assistant.mock_chat", user.id, {"section_key": payload.section_key, "message_length": len(payload.message)})
    response = (
        "Milestone 1 mock assistant: I can help plan, summarize supported routes, and explain safety gates. "
        "I cannot execute shell commands or launch real workflows."
    )
    return ChatResponse(project_id=payload.project_id, section_key=payload.section_key, response=response)
