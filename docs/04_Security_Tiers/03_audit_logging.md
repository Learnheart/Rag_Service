# Audit Logging Specification — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

Hệ thống audit logging của RAG Service QuickWin ghi lại **mọi hành động quan trọng** một cách **immutable** (không thể chỉnh sửa hoặc xóa). Audit logs phục vụ các mục đích:

- **Truy vết (Traceability):** Theo dõi ai đã làm gì, khi nào, trên resource nào.
- **Tuân thủ (Compliance):** Đáp ứng yêu cầu kiểm toán và quản trị dữ liệu.
- **An ninh (Security):** Phát hiện truy cập trái phép, đặc biệt trên dữ liệu `CONFIDENTIAL`.
- **Phân tích (Analytics):** Cung cấp dữ liệu cho Admin monitoring dashboard.

**Nguyên tắc cốt lõi:** Audit logs là **immutable** — chỉ có thể INSERT, không bao giờ UPDATE hoặc DELETE.

---

## 2. Audit Log Format

### 2.1 Cấu trúc bản ghi

Mỗi audit log entry bao gồm các trường sau:

| Trường | Kiểu dữ liệu | Bắt buộc | Mô tả |
|--------|--------------|----------|-------|
| `id` | UUID | Có | Primary key, auto-generated |
| `timestamp` | TIMESTAMP (UTC) | Có | Thời điểm hành động xảy ra |
| `actor_id` | UUID | Có | ID của user thực hiện hành động |
| `actor_role` | ENUM | Có | Role của actor: `admin` hoặc `user` |
| `action` | VARCHAR | Có | Loại hành động (xem danh sách ở mục 3) |
| `resource_type` | VARCHAR | Có | Loại resource bị tác động: `KB`, `Document`, `User`, `PipelineConfig`, `System` |
| `resource_id` | VARCHAR | Có | ID của resource bị tác động |
| `details` | JSONB | Có | Chi tiết thay đổi (xem mục 2.2) |
| `ip_address` | VARCHAR | Có | Địa chỉ IP của actor |
| `user_agent` | VARCHAR | Không | User-Agent header của request |
| `correlation_id` | VARCHAR | Có | Trace ID liên kết với request — dùng để trace xuyên suốt pipeline |
| `status` | ENUM | Có | `SUCCESS` hoặc `FAILURE` |
| `error_message` | TEXT | Không | Thông báo lỗi nếu `status = FAILURE` |

### 2.2 Chi tiết trường `details` (JSONB)

Nội dung của trường `details` thay đổi tùy theo loại `action`:

#### Cho action UPDATE

```json
{
  "before": {
    "visibility": "private",
    "classification": "INTERNAL"
  },
  "after": {
    "visibility": "custom",
    "classification": "CONFIDENTIAL"
  },
  "changed_fields": ["visibility", "classification"]
}
```

#### Cho action SHARE

```json
{
  "target_type": "user",
  "target_id": "user_002",
  "target_email": "user002@example.com",
  "permission_level": "query",
  "kb_name": "Finance Reports 2024"
}
```

#### Cho action DELETE (soft delete)

```json
{
  "document_name": "report-q3.pdf",
  "document_size_bytes": 2048576,
  "kb_id": "kb_001",
  "delete_type": "soft_delete"
}
```

#### Cho action PURGE

```json
{
  "document_name": "report-q3.pdf",
  "purge_reason": "auto_retention_expired",
  "retention_days": 30,
  "deleted_at": "2026-02-13T10:00:00Z",
  "purged_at": "2026-03-15T02:00:00Z",
  "storage_freed_bytes": 2048576
}
```

#### Cho action QUERY (trên CONFIDENTIAL KB)

```json
{
  "query_text": "Mức lương trung bình Q3 2024?",
  "kb_id": "kb_005",
  "kb_classification": "CONFIDENTIAL",
  "retrieved_document_ids": ["doc_001", "doc_003", "doc_007"],
  "retrieved_chunk_count": 10,
  "response_generated": true
}
```

#### Cho action CONFIG_CHANGE

```json
{
  "config_type": "ingestion_pipeline",
  "kb_id": "kb_001",
  "before": {
    "chunking.text.chunk_size": 512,
    "embedding.text.model": "jinaai-v3"
  },
  "after": {
    "chunking.text.chunk_size": 1024,
    "embedding.text.model": "jinaai-v3"
  }
}
```

---

## 3. Danh sách hành động bắt buộc audit

### 3.1 Knowledge Base

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `KB_CREATE` | Tạo Knowledge Base mới | `kb_name`, `visibility`, `classification`, `owner_id` |
| `KB_DELETE` | Soft delete KB | `kb_name`, `document_count`, `delete_type` |
| `KB_ARCHIVE` | Archive KB (tất cả documents → ARCHIVED) | `kb_name`, `document_count` |
| `KB_RESTORE` | Restore KB từ archive hoặc trash | `kb_name`, `restored_from` |
| `KB_VISIBILITY_CHANGE` | Thay đổi visibility (public/private/custom) | `before.visibility`, `after.visibility` |
| `KB_CLASSIFICATION_CHANGE` | Thay đổi classification level | `before.classification`, `after.classification` |
| `KB_EXPORT` | Export KB thành ZIP | `kb_name`, `document_count`, `export_size_bytes` |

### 3.2 Document

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `DOC_UPLOAD` | Upload document mới | `filename`, `file_type`, `size_bytes`, `kb_id` |
| `DOC_DELETE` | Soft delete document | `filename`, `kb_id`, `delete_type` |
| `DOC_RESTORE` | Restore document từ Trash | `filename`, `kb_id`, `restored_from` |
| `DOC_PURGE` | Purge document vĩnh viễn | `filename`, `purge_reason`, `storage_freed_bytes` |
| `DOC_RETRY` | Retry document bị lỗi | `filename`, `from_step`, `retry_count` |
| `DOC_ACCESS_CONFIDENTIAL` | Truy cập document CONFIDENTIAL | `filename`, `access_type` (`view`/`search`/`download`) |
| `DOC_DOWNLOAD_CONFIDENTIAL` | Download document CONFIDENTIAL | `filename`, `file_size_bytes` |

### 3.3 Permission

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `PERM_SHARE_KB` | Share KB cho user/group | `target_type`, `target_id`, `permission_level` |
| `PERM_REVOKE_KB` | Revoke share KB | `target_type`, `target_id`, `revoked_permission` |
| `PERM_CHANGE_DOC` | Thay đổi document permission | `before.permission_type`, `after.permission_type` |

### 3.4 Pipeline Config

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `CONFIG_CHUNKING` | Thay đổi chunking strategy | `before`, `after` (chunking config) |
| `CONFIG_EMBEDDING` | Thay đổi embedding model | `before.model`, `after.model` |
| `CONFIG_SEARCH` | Thay đổi search config | `before`, `after` (search mode, weights) |
| `CONFIG_RERANKER` | Thay đổi reranker config | `before`, `after` (enabled, model, threshold) |
| `CONFIG_LLM` | Thay đổi LLM config | `before`, `after` (model, temperature) |

### 3.5 User Management

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `USER_CREATE` | Tạo user mới (self-register hoặc Admin tạo) | `email`, `auth_provider`, `created_by` |
| `USER_DEACTIVATE` | Deactivate user | `user_email`, `reason`, `kb_action` (`transfer`/`archive`/`delete`) |
| `USER_BAN` | Ban user vĩnh viễn | `user_email`, `reason` |
| `USER_ACTIVATE` | Reactivate user | `user_email` |
| `USER_ROLE_CHANGE` | Thay đổi role | `before.role`, `after.role` |
| `USER_OFFBOARD` | Offboarding hoàn tất | `user_email`, `kb_transferred`, `kb_archived`, `kb_deleted` |

### 3.6 Query (CONFIDENTIAL)

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `QUERY_CONFIDENTIAL` | Truy vấn trên KB có label CONFIDENTIAL | `query_text`, `kb_id`, `retrieved_document_ids`, `chunk_count` |

### 3.7 System

| Action | Mô tả | Trường `details` chính |
|--------|-------|----------------------|
| `SYS_RETENTION_CHANGE` | Thay đổi retention policy | `before`, `after` (retention config) |
| `SYS_CONFIG_CHANGE` | Thay đổi system config | `before`, `after` (system config) |
| `SYS_FORCE_PURGE` | Admin force purge documents | `document_ids`, `purge_count` |
| `SYS_QUOTA_CHANGE` | Thay đổi quota hệ thống | `before`, `after` (quota values) |

---

## 4. Structured Logging (Application Logs)

Ngoài audit logs (lưu trong PostgreSQL), hệ thống sử dụng **structured logging** cho application logs phục vụ debugging và monitoring.

### 4.1 Format

Tất cả application logs tuân theo format JSON:

```json
{
  "timestamp": "2026-03-15T10:30:00.123Z",
  "level": "INFO",
  "service": "ingestion-worker",
  "correlation_id": "corr_abc123",
  "step": "embed",
  "status": "SUCCESS",
  "duration_ms": 340,
  "message": "Embedding completed for 95 chunks",
  "metadata": {
    "document_id": "doc_hash_1",
    "kb_id": "kb_001",
    "chunk_count": 95,
    "model": "jinaai-v3"
  }
}
```

### 4.2 Các trường bắt buộc

| Trường | Mô tả |
|--------|-------|
| `timestamp` | Thời điểm log (ISO 8601, UTC) |
| `level` | Log level: `DEBUG`, `INFO`, `WARN`, `ERROR`, `FATAL` |
| `service` | Tên service phát sinh log |
| `correlation_id` | Unique ID per request — trace xuyên suốt pipeline |
| `step` | Pipeline step hiện tại: `parse`, `segment`, `chunk`, `embed`, `index`, `search`, `rerank`, `llm` |
| `status` | `SUCCESS`, `FAILURE`, `RETRY`, `SKIP` |
| `duration_ms` | Thời gian thực hiện step (milliseconds) |
| `message` | Mô tả ngắn gọn |

### 4.3 Các trường tùy chọn

| Trường | Mô tả |
|--------|-------|
| `error_type` | Loại lỗi (nếu `status = FAILURE`): `TIMEOUT`, `CONNECTION_ERROR`, `VALIDATION_ERROR`, `INTERNAL_ERROR` |
| `error_message` | Chi tiết lỗi |
| `retry_count` | Số lần retry đã thực hiện |
| `metadata` | JSON object chứa thông tin bổ sung theo context |

### 4.4 Ví dụ log theo pipeline step

#### Ingestion Pipeline

```json
{"timestamp":"2026-03-15T10:30:00.100Z","level":"INFO","service":"ingestion-worker","correlation_id":"corr_001","step":"parse","status":"SUCCESS","duration_ms":1200,"message":"PDF parsed successfully","metadata":{"document_id":"doc_001","pages":45,"file_size_mb":12.5}}

{"timestamp":"2026-03-15T10:30:01.300Z","level":"INFO","service":"ingestion-worker","correlation_id":"corr_001","step":"segment","status":"SUCCESS","duration_ms":450,"message":"Content segmented into 3 types","metadata":{"document_id":"doc_001","segments":{"TEXT":38,"TABLE":5,"CODE":2}}}

{"timestamp":"2026-03-15T10:30:01.750Z","level":"INFO","service":"ingestion-worker","correlation_id":"corr_001","step":"chunk","status":"SUCCESS","duration_ms":320,"message":"Document chunked into 95 chunks","metadata":{"document_id":"doc_001","chunk_count":95}}

{"timestamp":"2026-03-15T10:30:02.090Z","level":"INFO","service":"ingestion-worker","correlation_id":"corr_001","step":"embed","status":"SUCCESS","duration_ms":2400,"message":"Embeddings generated","metadata":{"document_id":"doc_001","chunk_count":95,"model":"jinaai-v3","batch_count":1}}

{"timestamp":"2026-03-15T10:30:04.490Z","level":"INFO","service":"ingestion-worker","correlation_id":"corr_001","step":"index","status":"SUCCESS","duration_ms":800,"message":"Indexed to Milvus and Elasticsearch","metadata":{"document_id":"doc_001","milvus_indexed":95,"es_indexed":95}}
```

#### Retrieval Pipeline

```json
{"timestamp":"2026-03-15T11:00:00.000Z","level":"INFO","service":"retrieval-worker","correlation_id":"corr_002","step":"search","status":"SUCCESS","duration_ms":210,"message":"Hybrid search completed","metadata":{"kb_id":"kb_001","vector_results":20,"text_results":18,"fused_results":25}}

{"timestamp":"2026-03-15T11:00:00.210Z","level":"INFO","service":"retrieval-worker","correlation_id":"corr_002","step":"rerank","status":"SUCCESS","duration_ms":340,"message":"Reranking completed","metadata":{"input_count":25,"output_count":10,"model":"bge-reranker-v2-m3"}}

{"timestamp":"2026-03-15T11:00:00.550Z","level":"INFO","service":"retrieval-worker","correlation_id":"corr_002","step":"llm","status":"SUCCESS","duration_ms":2100,"message":"Answer generated","metadata":{"model":"gpt-4","tokens_used":1250,"temperature":0.7}}
```

#### Error Log

```json
{"timestamp":"2026-03-15T10:35:00.000Z","level":"ERROR","service":"ingestion-worker","correlation_id":"corr_003","step":"embed","status":"FAILURE","duration_ms":5000,"message":"Embedding service timeout","error_type":"TIMEOUT","error_message":"Connection to AIEP timed out after 5000ms","retry_count":2,"metadata":{"document_id":"doc_002","chunk_count":50,"model":"jinaai-v3"}}
```

---

## 5. Correlation ID

### 5.1 Định nghĩa

- Mỗi request (upload document hoặc query) được gắn **một unique Correlation ID** tại API Gateway.
- Correlation ID được truyền xuyên suốt mọi step trong pipeline.
- Format: `corr_{uuid_v4}` (ví dụ: `corr_a1b2c3d4-e5f6-7890-abcd-ef1234567890`)

### 5.2 Truyền tải

| Layer | Cách truyền |
|-------|------------|
| API Gateway → Client | Header `X-Correlation-ID` trong response |
| API Gateway → Queue | Trường `correlation_id` trong message |
| Worker → Service | Trường `correlation_id` trong request context |
| Service → Log | Trường `correlation_id` trong mọi log entry |
| Service → Audit Log | Trường `correlation_id` trong audit log record |

### 5.3 Truy vết

Admin có thể sử dụng Correlation ID để:

1. Tìm tất cả log entries liên quan đến một request cụ thể.
2. Theo dõi request đi qua từng step trong pipeline.
3. Xác định step nào gây lỗi và thời gian xử lý từng step.

---

## 6. Lưu trữ và Retention

### 6.1 Audit Logs

| Thuộc tính | Giá trị |
|------------|---------|
| Lưu trữ | PostgreSQL (bảng `audit_logs`) |
| Retention | 365 ngày (configurable — chỉ tăng, không giảm) |
| Immutability | Không cho phép UPDATE hoặc DELETE |
| Partitioning | Partition theo tháng (`audit_logs_2026_01`, `audit_logs_2026_02`, ...) |
| Indexing | Index trên `timestamp`, `actor_id`, `action`, `resource_type`, `correlation_id` |
| Archiving | Sau retention period → chuyển sang cold storage (nếu có) |

### 6.2 Application Logs

| Thuộc tính | Giá trị |
|------------|---------|
| Lưu trữ | Centralized logging (Elasticsearch/Loki/tương đương) |
| Retention | 30 ngày (pipeline logs), 90 ngày (query logs) |
| Format | JSON structured |
| Rotation | Auto rotate sau retention period |

---

## 7. Truy vấn Audit Logs

### 7.1 API

```yaml
GET /api/v1/admin/audit-logs
```

**Query Parameters:**

| Parameter | Kiểu | Mô tả |
|-----------|------|-------|
| `from_date` | ISO 8601 | Ngày bắt đầu |
| `to_date` | ISO 8601 | Ngày kết thúc |
| `actor_id` | UUID | Lọc theo user |
| `action` | VARCHAR | Lọc theo loại action |
| `resource_type` | VARCHAR | Lọc theo loại resource |
| `resource_id` | VARCHAR | Lọc theo resource ID |
| `correlation_id` | VARCHAR | Lọc theo correlation ID |
| `status` | ENUM | `SUCCESS` hoặc `FAILURE` |
| `page` | INT | Trang hiện tại (default: 1) |
| `page_size` | INT | Số records per page (default: 20, max: 100) |

### 7.2 Export

```yaml
POST /api/v1/admin/audit-logs/export
```

Hỗ trợ export theo time range, với filter, ra format CSV hoặc JSON (xem chi tiết tại `02_data_governance.md`).

---

## 8. Giám sát và Cảnh báo

### 8.1 Audit-related Alerts

| Sự kiện | Mức độ | Hành động |
|---------|--------|-----------|
| Truy cập CONFIDENTIAL document | Info | Ghi log, hiển thị trên Admin dashboard |
| Nhiều lần truy cập CONFIDENTIAL bất thường (> 10 lần/giờ từ 1 user) | Warning | Thông báo Admin |
| Permission change trên CONFIDENTIAL KB | Warning | Thông báo Admin |
| User bị deactivate/ban | Info | Ghi audit log, hiển thị trên dashboard |
| System config change | Warning | Thông báo Admin |
| Retention policy change | Warning | Thông báo Admin |
| Force purge thực hiện | Warning | Thông báo Admin |

### 8.2 Dashboard Metrics (Audit-related)

Admin monitoring dashboard hiển thị:

- **Recent permission changes:** Thay đổi quyền truy cập gần đây
- **CONFIDENTIAL access:** Danh sách truy cập tài liệu CONFIDENTIAL gần đây
- **Config changes:** Thay đổi cấu hình pipeline/system gần đây
- **Failed actions:** Hành động thất bại gần đây (upload fail, query fail, v.v.)
- **User activity:** Số actions per user trong 7/30 ngày

---

## 9. Bảo mật Audit Logs

| Biện pháp | Mô tả |
|-----------|-------|
| **Immutability** | Không cho phép UPDATE/DELETE trên bảng `audit_logs`. Enforce bằng database trigger hoặc application-level check |
| **Access Control** | Chỉ Admin mới có quyền đọc audit logs qua API |
| **Integrity Check** | Hash chain (optional) — mỗi record chứa hash của record trước để phát hiện tampering |
| **Encryption at Rest** | Audit logs được mã hóa trên disk (PostgreSQL encryption) |
| **Backup** | Audit logs được backup cùng PostgreSQL (daily full + WAL continuous) |
| **Separation** | Audit logs nằm trong schema/partition riêng để tránh ảnh hưởng performance |

---

## 10. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_rbac_permission.md](01_rbac_permission.md) | RBAC và Permission Model — xác định actions nào cần audit |
| [02_data_governance.md](02_data_governance.md) | Data Governance — retention policy cho audit logs |
| [04_quota_rate_limiting.md](04_quota_rate_limiting.md) | Quota — audit khi thay đổi quota |
| [05_error_handling.md](05_error_handling.md) | Error Handling — structured logging format |
| [06_user_lifecycle.md](06_user_lifecycle.md) | User Lifecycle — audit onboarding/offboarding |
| [../02_System_Architecture/03_api_design.md](../02_System_Architecture/03_api_design.md) | API Design — audit log endpoints |
