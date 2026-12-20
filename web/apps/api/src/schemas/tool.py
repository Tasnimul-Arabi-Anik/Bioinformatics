from pydantic import BaseModel, Field


class ToolInvokeRequest(BaseModel):
    tool_name: str = Field(min_length=1, max_length=120)
    project_id: str | None = None
    arguments: dict = Field(default_factory=dict)
    confirmed: bool = False


class ToolInvokeResponse(BaseModel):
    tool_name: str
    status: str
    result: dict
    audit_event_type: str | None = None
