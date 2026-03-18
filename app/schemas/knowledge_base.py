from pydantic import BaseModel, Field


class KBCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str | None = None
    visibility: str = Field(default="private", pattern="^(public|private|custom)$")
    classification: str = Field(default="INTERNAL", pattern="^(PUBLIC|INTERNAL|CONFIDENTIAL)$")


class KBUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = None
    visibility: str | None = Field(default=None, pattern="^(public|private|custom)$")
    classification: str | None = Field(default=None, pattern="^(PUBLIC|INTERNAL|CONFIDENTIAL)$")


class KBResponse(BaseModel):
    id: str
    name: str
    description: str | None = None
    visibility: str
    classification: str
    owner_id: str
    document_count: int = 0
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


class KBShareRequest(BaseModel):
    target_type: str = Field(pattern="^(user|group)$")
    target_id: str
    permission_level: str = Field(default="query", pattern="^(query|write|manage)$")


class KBShareResponse(BaseModel):
    id: str
    kb_id: str
    target_type: str
    target_id: str
    permission_level: str
    created_at: str

    model_config = {"from_attributes": True}
