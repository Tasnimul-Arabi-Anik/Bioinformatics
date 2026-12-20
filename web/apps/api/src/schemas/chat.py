from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    project_id: str
    section_key: str = Field(pattern=r"^[a-z0-9_]+$")
    message: str = Field(min_length=1, max_length=8000)


class ChatResponse(BaseModel):
    project_id: str
    section_key: str
    response: str
    model: str = "mock-assistant"
    tool_calls: list[dict] = Field(default_factory=list)
