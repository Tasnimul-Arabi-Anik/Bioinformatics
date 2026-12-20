from pydantic import BaseModel, Field


class InputRegisterRequest(BaseModel):
    original_filename: str = Field(min_length=1, max_length=255)
    file_kind: str = Field(default="other", max_length=40)
    size_bytes: int = Field(ge=0)
    checksum_sha256: str | None = Field(default=None, max_length=64)
    storage_mode: str = Field(default="uploaded", pattern=r"^(uploaded|linked)$")
    source_uri: str | None = Field(default=None, max_length=2000)


class InputFileRecord(BaseModel):
    id: str
    original_filename: str
    stored_relative_path: str
    file_kind: str
    size_bytes: int
    checksum_sha256: str | None = None
    validation_status: str
    storage_mode: str
