from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    slug: str | None = Field(default=None, max_length=80)
    domain: str = Field(default="bacterial_wgs", max_length=80)


class ProjectSummary(BaseModel):
    id: str
    title: str
    slug: str
    domain: str
    status: str
    storage_path: str
