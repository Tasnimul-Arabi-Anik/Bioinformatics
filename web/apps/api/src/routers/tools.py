from fastapi import APIRouter, Depends, HTTPException

from schemas.tool import ToolInvokeRequest, ToolInvokeResponse
from services.auth import CurrentUser, get_current_user
from services.tool_registry import ToolInvocationError, invoke_tool, list_tool_definitions

router = APIRouter(prefix="/tools", tags=["tools"])


@router.get("")
def list_tools(user: CurrentUser = Depends(get_current_user)) -> list[dict]:
    return list_tool_definitions()


@router.post("/invoke", response_model=ToolInvokeResponse)
def invoke(payload: ToolInvokeRequest, user: CurrentUser = Depends(get_current_user)) -> ToolInvokeResponse:
    try:
        result = invoke_tool(payload.tool_name, payload.project_id, payload.arguments, user.id, payload.confirmed)
    except ToolInvocationError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    return ToolInvokeResponse(**result)
