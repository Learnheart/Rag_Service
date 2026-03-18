from pydantic import BaseModel, Field


# ──────────────────────────────────────────────
# User Management
# ──────────────────────────────────────────────

class AdminUserCreate(BaseModel):
    email: str = Field(max_length=255)
    password: str = Field(min_length=8)
    display_name: str = Field(max_length=100)
    role: str = Field(default="user", pattern="^(admin|user)$")


class AdminUserUpdate(BaseModel):
    display_name: str | None = Field(default=None, max_length=100)
    role: str | None = Field(default=None, pattern="^(admin|user)$")


class AdminUserResponse(BaseModel):
    id: str
    email: str
    display_name: str
    role: str
    status: str
    last_login_at: str | None = None
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────
# System Config
# ──────────────────────────────────────────────

class SystemConfigResponse(BaseModel):
    configs: dict


class SystemConfigUpdate(BaseModel):
    configs: dict  # key-value pairs cần upsert


# ──────────────────────────────────────────────
# Quota
# ──────────────────────────────────────────────

class QuotaStatusResponse(BaseModel):
    quotas: dict  # {name: {limit, used}}


class QuotaUpdateRequest(BaseModel):
    max_kb_per_user: int | None = None
    max_storage_gb: int | None = None
    max_docs_per_kb: int | None = None
    max_doc_size_mb: int | None = None
    query_rate_per_minute: int | None = None


# ──────────────────────────────────────────────
# Audit
# ──────────────────────────────────────────────

class AuditLogResponse(BaseModel):
    id: str
    timestamp: str
    actor_id: str
    actor_role: str
    action: str
    resource_type: str
    resource_id: str
    details: dict
    status: str
    ip_address: str | None = None
    correlation_id: str | None = None

    model_config = {"from_attributes": True}


class AuditExportRequest(BaseModel):
    format: str = Field(default="json", pattern="^(json|csv)$")
    from_date: str | None = None
    to_date: str | None = None
    action: str | None = None


# ──────────────────────────────────────────────
# Dead Letter Queue (DLQ)
# ──────────────────────────────────────────────

class DLQItemResponse(BaseModel):
    id: str
    kb_id: str
    filename: str
    file_type: str
    status: str
    error_message: str | None = None
    error_step: str | None = None
    retry_count: int
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}


# ──────────────────────────────────────────────
# Dashboard
# ──────────────────────────────────────────────

class DashboardMetrics(BaseModel):
    total_users: int
    total_kbs: int
    total_documents: int
    total_storage_bytes: int
    documents_by_status: dict


class IngestionHealthResponse(BaseModel):
    processing_count: int
    failed_count: int
    completed_count: int
    avg_duration_ms: float | None = None


class QueryMetricsResponse(BaseModel):
    total_queries: int
    avg_latency_ms: float | None = None
    p95_latency_ms: float | None = None
