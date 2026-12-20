from pydantic import BaseModel, Field


class MockRunCreate(BaseModel):
    project_id: str
    route: str = Field(min_length=1, max_length=120)


class PipelineRunSummary(BaseModel):
    id: str
    project_id: str
    route: str
    status: str
    command_manifest_path: str | None = None
    run_manifest_path: str | None = None
