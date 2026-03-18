from pydantic import BaseModel, Field


class DocumentResponse(BaseModel):
    id: str
    kb_id: str
    filename: str
    file_type: str
    file_size: int
    status: str
    content_type_detected: str | None = None
    error_message: str | None = None
    error_step: str | None = None
    retry_count: int = 0
    chunk_count: int = 0
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class UploadResponse(BaseModel):
    uploaded: list[DocumentResponse]
    conflicts: list[dict] = []
    request_id: str


class ConflictResolveRequest(BaseModel):
    document_id: str
    strategy: str = Field(pattern="^(skip|rename|replace)$")


class RetryRequest(BaseModel):
    from_step: str = Field(default="parse", pattern="^(parse|segment|chunk|embed|index)$")
