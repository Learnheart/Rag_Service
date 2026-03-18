# Thiết kế API — RAG Service QuickWin

[CẬP NHẬT: 09/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.1) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

API được xây dựng trên **FastAPI (Python)**, tuân thủ RESTful conventions, versioned tại `/api/v1/`. Mọi endpoint yêu cầu authentication qua Bearer token (JWT) (trừ health check và các endpoint đăng ký/đăng nhập).

**Base URL:** `/api/v1`

**Conventions:**

| Quy tắc | Mô tả |
|---------|-------|
| Format | JSON (request & response) |
| Auth | Bearer token (JWT — Email/OAuth2) |
| Pagination | `?page=1&page_size=20` (default page_size = 20) |
| Error format | `{ "error_code": "...", "message": "...", "details": {...} }` |
| Correlation ID | Mọi request gắn `X-Correlation-ID` header, trace xuyên suốt pipeline |
| Rate Limiting | 60 queries/phút per user — HTTP 429 khi vượt |

---

## 2. Authentication & Authorization

### 2.1 Roles

| Role | Quyền |
|------|-------|
| **Admin** | Quản trị hệ thống: user, quota, audit, governance |
| **User** | Tạo KB, upload tài liệu, cấu hình pipeline, share KB, truy vấn |

### 2.2 Permission Model

- **KB-level permissions** — KB owner share KB cho user/group khác
- **Document-level permissions** — Kế thừa từ KB (public/private/custom), có thể override

---

## 3. API Endpoints

### 3.1 Knowledge Base APIs

```yaml
# CRUD Knowledge Base
POST   /api/v1/knowledge-bases                          # Tạo KB mới
GET    /api/v1/knowledge-bases                          # Liệt kê KB (chỉ KB user có quyền)
GET    /api/v1/knowledge-bases/{kb_id}                  # Chi tiết KB
PUT    /api/v1/knowledge-bases/{kb_id}                  # Cập nhật KB
DELETE /api/v1/knowledge-bases/{kb_id}                  # Soft delete KB

# KB Sharing & Permissions
POST   /api/v1/knowledge-bases/{kb_id}/share            # Share KB cho user/group
DELETE /api/v1/knowledge-bases/{kb_id}/share/{share_id}  # Revoke share
GET    /api/v1/knowledge-bases/{kb_id}/permissions       # Xem danh sách permissions

# KB Export
POST   /api/v1/knowledge-bases/{kb_id}/export            # Export KB (documents + metadata + config) → ZIP
```

**Tạo KB — Request:**

```json
{
  "name": "Finance Reports 2024",
  "description": "Tài liệu tài chính Q1-Q4 2024",
  "visibility": "custom",
  "classification": "INTERNAL"
}
```

**Tạo KB — Response:**

```json
{
  "id": "kb_001",
  "name": "Finance Reports 2024",
  "description": "Tài liệu tài chính Q1-Q4 2024",
  "visibility": "custom",
  "classification": "INTERNAL",
  "owner_id": "user_001",
  "document_count": 0,
  "created_at": "2026-03-09T10:00:00Z"
}
```

**Share KB — Request:**

```json
{
  "target_type": "user",
  "target_id": "user_002",
  "permission_level": "query"
}
```

### 3.2 Document APIs

```yaml
# Upload & Management
POST   /api/v1/knowledge-bases/{kb_id}/documents/upload          # Upload document(s)
POST   /api/v1/knowledge-bases/{kb_id}/documents/upload/resolve  # Resolve conflict (skip/rename/replace)
GET    /api/v1/knowledge-bases/{kb_id}/documents                 # Liệt kê documents trong KB
GET    /api/v1/documents/{doc_id}                                # Chi tiết document
DELETE /api/v1/documents/{doc_id}                                # Soft delete document

# Retry failed documents
POST   /api/v1/documents/{doc_id}/retry                          # Retry từ step bị lỗi

# Trash
GET    /api/v1/knowledge-bases/{kb_id}/trash                     # Liệt kê documents trong Trash
POST   /api/v1/knowledge-bases/{kb_id}/trash/restore             # Restore document(s) từ Trash
```

**Upload — Request:**

```
POST /api/v1/knowledge-bases/{kb_id}/documents/upload
Content-Type: multipart/form-data

files: [file1.pdf, file2.docx]
conflict_strategy: "skip"   # skip | rename | replace (optional, default: skip)
```

**Upload — Response:**

```json
{
  "uploaded": [
    {
      "id": "doc_hash_1",
      "filename": "file1.pdf",
      "status": "PROCESSING",
      "size_bytes": 1048576
    }
  ],
  "conflicts": [
    {
      "id": "doc_hash_2",
      "filename": "file2.docx",
      "existing_id": "doc_hash_2",
      "options": ["skip", "rename", "replace"]
    }
  ],
  "request_id": "req_001"
}
```

**Document Status Values:**

| Status | Mô tả |
|--------|-------|
| `PENDING` | Chờ xử lý trong queue |
| `PROCESSING` | Đang được worker xử lý |
| `COMPLETED` | Ingestion hoàn tất, sẵn sàng search |
| `FAILED` | Thất bại sau 3 lần retry — kèm error details |
| `PARTIAL_FAILED` | Một số chunks thất bại — cho phép retry riêng chunks lỗi |
| `CANCELLED` | Bị cancel bởi user |

**Retry — Request:**

```json
{
  "from_step": "embed"
}
```

> Retry từ step bị lỗi, không cần chạy lại từ đầu. Các step: `parse`, `segment`, `chunk`, `embed`, `index`.

### 3.3 Query APIs

```yaml
# Sync query
POST   /api/v1/knowledge-bases/{kb_id}/query             # Query đồng bộ — chờ kết quả

# Async query
POST   /api/v1/knowledge-bases/{kb_id}/query/async        # Query bất đồng bộ — nhận job_id
GET    /api/v1/jobs/{job_id}                               # Poll kết quả job
```

**Query — Request:**

```json
{
  "query": "Doanh thu Q3 2024 là bao nhiêu?",
  "pipeline_config": {
    "search": {
      "mode": "hybrid",
      "vector_weight": 0.6,
      "text_weight": 0.4
    },
    "reranking": {
      "enabled": true,
      "top_k": 10
    },
    "llm": {
      "temperature": 0.7
    }
  }
}
```

> `pipeline_config` là optional — nếu không truyền, sử dụng config mặc định của KB.

**Query — Response (Sync):**

```json
{
  "answer": "Doanh thu Q3 2024 đạt 15.2 tỷ VND, tăng 12% so với cùng kỳ năm trước.",
  "sources": [
    {
      "chunk_id": "chunk_001",
      "document_id": "doc_hash_1",
      "document_name": "bao-cao-tai-chinh-2024.pdf",
      "content": "...",
      "page": 12,
      "relevance_score": 0.92,
      "reranker_score": 0.87
    }
  ],
  "metadata": {
    "total_chunks_retrieved": 20,
    "chunks_after_rerank": 10,
    "latency_ms": {
      "query_processing": 120,
      "embedding": 85,
      "search": 210,
      "reranking": 340,
      "llm_generation": 2100,
      "total": 2855
    },
    "search_mode": "hybrid",
    "correlation_id": "corr_abc123"
  }
}
```

**Async Query — Response:**

```json
{
  "job_id": "job_001",
  "status": "PENDING",
  "created_at": "2026-03-09T10:05:00Z"
}
```

**Job Status — Response:**

```json
{
  "job_id": "job_001",
  "status": "COMPLETED",
  "result": { "answer": "...", "sources": [...], "metadata": {...} },
  "created_at": "2026-03-09T10:05:00Z",
  "completed_at": "2026-03-09T10:05:03Z"
}
```

### 3.4 Pipeline Config APIs

```yaml
# Ingestion Pipeline
GET    /api/v1/knowledge-bases/{kb_id}/pipelines/ingestion       # Xem config hiện tại
PUT    /api/v1/knowledge-bases/{kb_id}/pipelines/ingestion       # Cập nhật config

# Retrieval Pipeline
GET    /api/v1/knowledge-bases/{kb_id}/pipelines/retrieval       # Xem config hiện tại
PUT    /api/v1/knowledge-bases/{kb_id}/pipelines/retrieval       # Cập nhật config
```

**Ingestion Pipeline Config — Request (ví dụ partial update):**

```json
{
  "chunking": {
    "text": {
      "chunk_size": 1024,
      "chunk_overlap": 100
    }
  },
  "embedding": {
    "text": {
      "model": "jinaai-v3"
    }
  }
}
```

> Chỉ cần gửi fields muốn thay đổi — các fields khác giữ nguyên smart defaults.

### 3.5 Admin APIs

```yaml
# User Management
GET    /api/v1/admin/users                                # Liệt kê users
POST   /api/v1/admin/users                                # Tạo user mới
PUT    /api/v1/admin/users/{user_id}                      # Cập nhật user
POST   /api/v1/admin/users/{user_id}/deactivate           # Deactivate user (offboarding)
POST   /api/v1/admin/users/{user_id}/activate             # Reactivate user

# System Config
GET    /api/v1/admin/config                                # Xem cấu hình hệ thống
PUT    /api/v1/admin/config                                # Cập nhật cấu hình hệ thống

# Quota Management
GET    /api/v1/admin/quota                                 # Xem quota hiện tại vs usage (system-wide)
PUT    /api/v1/admin/quota                                 # Cập nhật quota hệ thống

# Audit Logs
GET    /api/v1/admin/audit-logs                            # Xem audit logs (filter by time, actor, action)
POST   /api/v1/admin/audit-logs/export                     # Export audit logs → CSV/JSON

# DLQ (Dead Letter Queue)
GET    /api/v1/admin/dlq                                   # Xem documents trong DLQ
POST   /api/v1/admin/dlq/{doc_id}/retry                    # Retry document từ DLQ
POST   /api/v1/admin/dlq/{doc_id}/dismiss                  # Dismiss document khỏi DLQ

# Monitoring Dashboard
GET    /api/v1/admin/dashboard/metrics                     # Metrics tổng hợp
GET    /api/v1/admin/dashboard/ingestion-health            # Ingestion health metrics
GET    /api/v1/admin/dashboard/query-metrics               # Query metrics (P50, P95, top KBs)

# Data Management
POST   /api/v1/admin/purge                                 # Force purge documents đã soft-delete
```

**Quota — Response:**

```json
{
  "quotas": {
    "max_knowledge_bases": { "limit": 50, "used": 12 },
    "max_storage_gb": { "limit": 100, "used": 45.2, "warning_threshold_pct": 80 },
    "max_documents_per_kb": { "limit": 10000 },
    "max_document_size_mb": { "limit": 200 },
    "ingestion_concurrency": { "limit": 10, "active": 3 },
    "query_rate_per_minute": { "limit": 60 },
    "exports_per_day": { "limit": 5, "used_today": 1 }
  }
}
```

### 3.6 Health Check API

```yaml
GET    /health                                             # Health check (không cần auth)
GET    /health/dependencies                                # Health check với dependency status
```

**Health — Response:**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "dependencies": {
    "postgresql": "healthy",
    "milvus": "healthy",
    "elasticsearch": "healthy",
    "minio": "healthy",
    "redis": "healthy",
    "aiep": "healthy"
  }
}
```

---

## 4. Error Handling

### 4.1 Error Response Format

```json
{
  "error_code": "DOCUMENT_SIZE_EXCEEDED",
  "message": "File vượt quá kích thước tối đa cho phép (200 MB).",
  "details": {
    "max_size_mb": 200,
    "actual_size_mb": 256.3
  },
  "correlation_id": "corr_abc123",
  "suggestion": "Vui lòng chia nhỏ file hoặc liên hệ Admin để tăng quota."
}
```

### 4.2 HTTP Status Codes

| Code | Sử dụng khi |
|------|-------------|
| `200` | Thành công |
| `201` | Tạo mới thành công |
| `202` | Accepted — async job đã được tạo |
| `400` | Bad request — validation error |
| `401` | Unauthorized — thiếu hoặc sai token |
| `403` | Forbidden — không có quyền |
| `404` | Not found |
| `409` | Conflict — document đã tồn tại |
| `429` | Too many requests — vượt rate limit |
| `500` | Internal server error |
| `503` | Service unavailable — dependency down |

---

## 5. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_high_level_architecture.md](01_high_level_architecture.md) | Kiến trúc tổng quan |
| [02_component_design.md](02_component_design.md) | Thiết kế thành phần chi tiết |
| [04_pipeline_design.md](04_pipeline_design.md) | Thiết kế pipeline |
| [05_deployment_architecture.md](05_deployment_architecture.md) | Kiến trúc triển khai |
