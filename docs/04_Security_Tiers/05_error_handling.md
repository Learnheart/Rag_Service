# Error Handling & Retry Strategy — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

> Nguồn chính thức: `00-project-brief-v2.md` (v2.2) · `architecture.md` (v4.1.0)

---

## 1. Tổng quan

Chiến lược xử lý lỗi của RAG Service QuickWin được thiết kế theo nguyên tắc:

- **Fail gracefully:** Không fail im lặng — luôn trả về thông báo lỗi có cấu trúc, dễ hiểu.
- **Retry with backoff:** Tự động retry với exponential backoff trước khi đánh dấu thất bại.
- **Partial failure handling:** Hỗ trợ xử lý lỗi từng phần — không cần chạy lại toàn bộ.
- **Graceful degradation:** Khi một service không khả dụng, hệ thống tự động fallback sang phương án thay thế.
- **Observability:** Mọi lỗi đều được log với correlation ID, step, error type, và duration.

---

## 2. Error Response Format

### 2.1 Cấu trúc chung

Mọi API error response tuân theo format thống nhất:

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

| Trường | Kiểu | Bắt buộc | Mô tả |
|--------|------|----------|-------|
| `error_code` | VARCHAR | Có | Mã lỗi máy đọc được (SCREAMING_SNAKE_CASE) |
| `message` | VARCHAR | Có | Thông báo lỗi dễ hiểu cho người dùng (tiếng Việt) |
| `details` | JSON | Không | Chi tiết bổ sung tùy theo loại lỗi |
| `correlation_id` | VARCHAR | Có | Trace ID để tra cứu log |
| `suggestion` | VARCHAR | Không | Gợi ý cách khắc phục |

### 2.2 HTTP Status Codes

| Code | Ý nghĩa | Sử dụng khi |
|------|---------|------------|
| `200` | OK | Thành công |
| `201` | Created | Tạo mới thành công |
| `202` | Accepted | Async job đã được tạo |
| `400` | Bad Request | Validation error — request không hợp lệ |
| `401` | Unauthorized | Thiếu hoặc sai token |
| `403` | Forbidden | Không có quyền truy cập resource |
| `404` | Not Found | Resource không tồn tại |
| `409` | Conflict | Document đã tồn tại (conflict) |
| `429` | Too Many Requests | Vượt rate limit |
| `500` | Internal Server Error | Lỗi hệ thống không mong đợi |
| `503` | Service Unavailable | Dependency service đang down |

### 2.3 Danh sách Error Codes

| Error Code | HTTP | Mô tả |
|-----------|------|-------|
| `VALIDATION_ERROR` | 400 | Request body không hợp lệ |
| `INVALID_FILE_TYPE` | 400 | Loại file không được hỗ trợ |
| `DOCUMENT_SIZE_EXCEEDED` | 400 | File vượt quá kích thước cho phép |
| `UNAUTHORIZED` | 401 | Token không hợp lệ hoặc hết hạn |
| `FORBIDDEN` | 403 | Không có quyền truy cập |
| `KB_QUOTA_EXCEEDED` | 403 | Đã đạt giới hạn số KB |
| `STORAGE_QUOTA_EXCEEDED` | 403 | Đã đạt giới hạn dung lượng |
| `DOCUMENT_QUOTA_EXCEEDED` | 403 | Đã đạt giới hạn số documents trong KB |
| `KB_NOT_FOUND` | 404 | KB không tồn tại |
| `DOCUMENT_NOT_FOUND` | 404 | Document không tồn tại |
| `DOCUMENT_CONFLICT` | 409 | Document đã tồn tại trong KB |
| `RATE_LIMIT_EXCEEDED` | 429 | Vượt quá giới hạn queries/phút |
| `INGESTION_FAILED` | 500 | Pipeline ingestion thất bại |
| `SEARCH_FAILED` | 500 | Search engine lỗi |
| `LLM_GENERATION_FAILED` | 500 | LLM không thể sinh câu trả lời |
| `SERVICE_UNAVAILABLE` | 503 | Dependency service đang down |
| `CIRCUIT_BREAKER_OPEN` | 503 | Circuit breaker đang mở — service tạm thời không khả dụng |

---

## 3. Ingestion Pipeline — Error Handling

### 3.1 Pipeline Steps

Ingestion Pipeline bao gồm 5 steps tuần tự trong worker:

```
Document → Parse → Segment → Chunk → Embed → Index
```

Mỗi step có thể fail độc lập. Hệ thống hỗ trợ **retry từ step bị lỗi** — không cần chạy lại từ đầu.

### 3.2 Retry Policy

| Thuộc tính | Giá trị |
|------------|---------|
| Số lần retry tối đa | **3 lần** per step |
| Backoff strategy | **Exponential backoff** |
| Delay pattern | 2s → 4s → 8s |
| Retry scope | Per step (parse, segment, chunk, embed, index) |

**Sơ đồ retry:**

```
Step execution
    │
    ├── Thành công → Chuyển sang step tiếp theo
    │
    └── Thất bại
         │
         ├── Retry 1 (sau 2s)
         │    ├── Thành công → Chuyển sang step tiếp theo
         │    └── Thất bại
         │
         ├── Retry 2 (sau 4s)
         │    ├── Thành công → Chuyển sang step tiếp theo
         │    └── Thất bại
         │
         └── Retry 3 (sau 8s)
              ├── Thành công → Chuyển sang step tiếp theo
              └── Thất bại → Mark FAILED + ghi error details
```

### 3.3 Document Status sau lỗi

| Status | Điều kiện | Hành vi |
|--------|-----------|---------|
| `FAILED` | Step fail sau 3 lần retry | Document bị đánh dấu FAILED với error details (step, error type, timestamp). User có thể retry thủ công từ UI |
| `PARTIAL_FAILED` | Một số chunks thất bại, không phải tất cả | Document bị đánh dấu PARTIAL_FAILED. Chunks thành công vẫn tham gia search. User có thể retry chỉ chunks lỗi |

### 3.4 Failure Details

Khi document bị FAILED, hệ thống ghi lại chi tiết:

```json
{
  "document_id": "doc_hash_1",
  "status": "FAILED",
  "error": {
    "failed_step": "embed",
    "error_type": "TIMEOUT",
    "error_message": "Connection to AIEP timed out after 5000ms",
    "timestamp": "2026-03-15T10:35:08.000Z",
    "retry_count": 3,
    "retry_history": [
      {"attempt": 1, "timestamp": "2026-03-15T10:35:02.000Z", "error": "TIMEOUT"},
      {"attempt": 2, "timestamp": "2026-03-15T10:35:04.000Z", "error": "TIMEOUT"},
      {"attempt": 3, "timestamp": "2026-03-15T10:35:08.000Z", "error": "TIMEOUT"}
    ]
  }
}
```

### 3.5 Manual Retry

User có thể chọn document `FAILED` trên UI và trigger retry.

**API:**

```yaml
POST /api/v1/documents/{doc_id}/retry
```

**Request:**

```json
{
  "from_step": "embed"
}
```

**Hành vi:**

- Retry bắt đầu từ step bị lỗi (ví dụ: `embed`), **không cần chạy lại** các steps trước đó (parse, segment, chunk).
- Kết quả các steps trước được lấy từ cache/storage.
- Retry count được reset về 0.
- Các steps hợp lệ: `parse`, `segment`, `chunk`, `embed`, `index`.

### 3.6 Partial Failure

**Tình huống:** Document có 100 chunks, 95 embed thành công, 5 embed thất bại.

**Xử lý:**

```
100 chunks total
    │
    ├── 95 chunks → embed thành công → index thành công → tham gia search
    │
    └── 5 chunks → embed thất bại (sau 3 retries)
         │
         └── Document status = PARTIAL_FAILED
             User có thể retry chỉ 5 chunks lỗi
```

**API retry cho partial failure:**

```json
{
  "from_step": "embed",
  "chunk_ids": ["chunk_045", "chunk_067", "chunk_072", "chunk_088", "chunk_099"]
}
```

### 3.7 Dead Letter Queue (DLQ)

Documents liên tục thất bại (> 3 retries qua manual retry) được đẩy vào **Dead Letter Queue** để Admin review và xử lý thủ công.

| Thuộc tính | Giá trị |
|------------|---------|
| Điều kiện vào DLQ | Document fail > 3 lần retry (kể cả manual retry) |
| Lưu trữ | PostgreSQL (bảng riêng hoặc flag trên `uploaded_documents`) |
| Xem DLQ | Admin API: `GET /api/v1/admin/dlq` |
| Retry từ DLQ | Admin API: `POST /api/v1/admin/dlq/{doc_id}/retry` |
| Dismiss | Admin API: `POST /api/v1/admin/dlq/{doc_id}/dismiss` |
| Alerting | Cảnh báo khi DLQ size > threshold (configurable) |

**DLQ Response:**

```json
{
  "dlq_documents": [
    {
      "document_id": "doc_hash_1",
      "filename": "corrupt-file.pdf",
      "kb_id": "kb_001",
      "owner_email": "user001@example.com",
      "failed_step": "parse",
      "error_type": "PARSE_ERROR",
      "error_message": "PDF file is corrupted — cannot extract text",
      "total_retry_count": 5,
      "first_failed_at": "2026-03-10T08:00:00Z",
      "last_failed_at": "2026-03-15T10:00:00Z"
    }
  ],
  "total_count": 3,
  "page": 1,
  "page_size": 20
}
```

---

## 4. Retrieval Pipeline — Error Handling

### 4.1 Pipeline Steps

```
Query → [Query Processor] → Embed → Search → Rerank → LLM → Response
```

### 4.2 Retry Policy

| Thuộc tính | Giá trị |
|------------|---------|
| Số lần retry tối đa | **2 lần** cho external calls |
| Áp dụng cho | Embedding service, Reranker service, LLM service |
| Backoff | Exponential: 1s → 2s |

> Retrieval pipeline có retry ít hơn ingestion vì cần response nhanh (user đang chờ).

### 4.3 Timeout Configuration

| Service | Timeout | Mô tả |
|---------|---------|-------|
| **Embedding** (query vector) | **5 giây** | Chuyển query thành vector |
| **Vector Search** (Milvus) | **3 giây** | Tìm kiếm vector tương tự |
| **Fulltext Search** (Elasticsearch) | **3 giây** | Tìm kiếm fulltext |
| **Reranker** | **5 giây** | Rerank kết quả search |
| **LLM Generation** | **30 giây** | Sinh câu trả lời từ context |

### 4.4 Graceful Degradation

Khi một component trong retrieval pipeline không khả dụng, hệ thống **tự động fallback** thay vì trả lỗi.

| Scenario | Fallback | Ảnh hưởng |
|----------|----------|-----------|
| **Elasticsearch down** | Chỉ dùng Milvus (Vector Search only) | Kết quả search có thể kém chính xác hơn cho keyword queries |
| **Milvus down** | Chỉ dùng Elasticsearch (Fulltext Search only) | Kết quả search có thể kém chính xác hơn cho semantic queries |
| **Cả Milvus + ES down** | Trả lỗi `SERVICE_UNAVAILABLE` | Không thể search |
| **Reranker down** | Skip reranking, trả kết quả search trực tiếp | Kết quả không được rerank, có thể kém relevancy |
| **LLM down** | Trả kết quả search mà không có generated answer | User nhận chunks thay vì answer tổng hợp |

**Sơ đồ Graceful Degradation:**

```
Hybrid Search Request
    │
    ├── Milvus OK + ES OK → Hybrid (Vector + Fulltext) + RRF fusion
    ├── Milvus OK + ES DOWN → Vector Search only (cảnh báo user)
    ├── Milvus DOWN + ES OK → Fulltext Search only (cảnh báo user)
    └── Milvus DOWN + ES DOWN → HTTP 503 Service Unavailable

Reranker
    │
    ├── Reranker OK → Rerank results
    └── Reranker DOWN → Skip reranking (trả kết quả search trực tiếp)

LLM Generation
    │
    ├── LLM OK → Generate answer từ context
    └── LLM DOWN → Trả search results mà không có generated answer
```

**Degraded Response (ví dụ: ES down):**

```json
{
  "answer": "Doanh thu Q3 2024 đạt 15.2 tỷ VND...",
  "sources": [...],
  "metadata": {
    "search_mode": "vector_only",
    "degraded": true,
    "degradation_reason": "Elasticsearch unavailable — sử dụng Vector Search only",
    "correlation_id": "corr_abc123"
  }
}
```

---

## 5. Infrastructure Resilience

### 5.1 Circuit Breaker

Áp dụng **Circuit Breaker pattern** cho tất cả external dependencies để tránh cascade failures.

**Dependencies được bảo vệ bởi circuit breaker:**

- AI Endpoint Platform (AIEP) — embedding, reranker, LLM
- Milvus
- Elasticsearch

**Cấu hình:**

| Thuộc tính | Giá trị |
|------------|---------|
| Failure threshold | **5 failures** trong **30 giây** |
| Open state duration | **60 giây** |
| Half-open test requests | **1 request** |
| Recovery strategy | Half-open → test → success → close / fail → re-open |

**Sơ đồ trạng thái Circuit Breaker:**

```
┌──────────┐     5 failures      ┌──────────┐      60s timeout     ┌─────────────┐
│  CLOSED  │────in 30s──────────▶│   OPEN   │──────────────────────▶│  HALF-OPEN  │
│ (normal) │                     │ (reject  │                      │ (test 1 req)│
│          │◀────────────────────│  all)    │◀─────test fails──────│             │
│          │   test succeeds     │          │                      │             │
└──────────┘                     └──────────┘                      └─────────────┘
```

**Hành vi khi Circuit Breaker OPEN:**

```json
{
  "error_code": "CIRCUIT_BREAKER_OPEN",
  "message": "Service tạm thời không khả dụng. Hệ thống đang sử dụng phương án dự phòng.",
  "details": {
    "service": "elasticsearch",
    "circuit_state": "open",
    "retry_after_seconds": 45
  },
  "suggestion": "Vui lòng thử lại sau ít phút. Nếu bạn đang query, kết quả có thể sử dụng vector search only."
}
```

### 5.2 Correlation ID

| Thuộc tính | Giá trị |
|------------|---------|
| Format | `corr_{uuid_v4}` |
| Tạo tại | API Gateway (khi nhận request) |
| Truyền qua | Request context, queue message, service-to-service calls |
| Ghi vào | Mọi log entry (application log + audit log) |
| Trả về client | Header `X-Correlation-ID` |

**Mục đích:** Cho phép trace toàn bộ lifecycle của một request qua mọi service và step.

### 5.3 Structured Logging

Mọi application logs tuân theo format JSON:

```json
{
  "timestamp": "2026-03-15T10:30:00.123Z",
  "level": "ERROR",
  "service": "ingestion-worker",
  "correlation_id": "corr_abc123",
  "step": "embed",
  "status": "FAILURE",
  "duration_ms": 5000,
  "error_type": "TIMEOUT",
  "error_message": "Connection to AIEP timed out after 5000ms",
  "metadata": {
    "document_id": "doc_hash_1",
    "chunk_count": 50,
    "retry_count": 2
  }
}
```

Xem đặc tả chi tiết format tại [03_audit_logging.md](03_audit_logging.md), mục 4.

### 5.4 Health Checks

Mỗi service expose endpoint `/health` cho Kubernetes liveness/readiness probes.

**API:**

```yaml
GET /health                    # Health check cơ bản (không cần auth)
GET /health/dependencies       # Health check với dependency status (admin only)
```

**Response:**

```json
{
  "status": "healthy",
  "version": "1.0.0",
  "uptime_seconds": 86400,
  "dependencies": {
    "postgresql": { "status": "healthy", "latency_ms": 5 },
    "milvus": { "status": "healthy", "latency_ms": 12 },
    "elasticsearch": { "status": "degraded", "latency_ms": 450, "message": "High latency" },
    "minio": { "status": "healthy", "latency_ms": 8 },
    "redis": { "status": "healthy", "latency_ms": 2 },
    "aiep": { "status": "healthy", "latency_ms": 85 }
  }
}
```

**Kubernetes Probes:**

| Probe | Endpoint | Interval | Timeout | Failure Threshold |
|-------|----------|----------|---------|-------------------|
| **Liveness** | `/health` | 15s | 5s | 3 |
| **Readiness** | `/health/dependencies` | 10s | 10s | 2 |
| **Startup** | `/health` | 5s | 5s | 30 |

**Quy tắc:**

- **Liveness:** Kiểm tra service process còn sống không. Fail → K8s restart container.
- **Readiness:** Kiểm tra service + dependencies sẵn sàng nhận traffic. Fail → K8s stop routing traffic đến pod, nhưng không restart.
- **Startup:** Cho phép service khởi động chậm (ví dụ: load model, warm up cache).

### 5.5 Alerting

Hệ thống tự động cảnh báo khi phát hiện các tình huống bất thường.

| Sự kiện | Mức độ | Kênh thông báo |
|---------|--------|----------------|
| Circuit breaker **OPEN** | Critical | Admin notification + logging |
| DLQ size > threshold (mặc định: 10) | Warning | Admin notification |
| Worker queue backlog > threshold | Warning | Admin notification |
| Error rate > **5%** trong **5 phút** | Critical | Admin notification + logging |
| Service health = **unhealthy** | Critical | Admin notification |
| Service health = **degraded** | Warning | Logging |
| Ingestion worker utilization > 90% | Warning | Admin notification |

---

## 6. Error Handling by Layer

### 6.1 API Layer

| Loại lỗi | Xử lý |
|----------|-------|
| Validation error | HTTP 400 + chi tiết fields lỗi |
| Authentication error | HTTP 401 + gợi ý re-login |
| Authorization error | HTTP 403 + thông báo không có quyền |
| Not found | HTTP 404 + resource type + ID |
| Rate limit | HTTP 429 + `Retry-After` header |
| Internal error | HTTP 500 + correlation ID (không expose stack trace) |

### 6.2 Queue Layer

| Loại lỗi | Xử lý |
|----------|-------|
| Queue connection lost | Auto-reconnect với backoff (1s → 2s → 4s → max 30s) |
| Message processing fail | Retry theo policy → FAILED → DLQ |
| Message format invalid | Log error + skip message + alert |
| Queue full | Back-pressure: API trả HTTP 503, yêu cầu retry sau |

### 6.3 Worker Layer

| Loại lỗi | Xử lý |
|----------|-------|
| Worker crash | K8s auto-restart. Task chưa ACK sẽ được re-deliver |
| Worker OOM | K8s kill + restart. Task retry từ persistent state (PostgreSQL) |
| External service timeout | Retry theo policy + circuit breaker |
| Data corruption | Log error + mark FAILED + alert Admin |

### 6.4 Data Layer

| Loại lỗi | Xử lý |
|----------|-------|
| PostgreSQL down | Application fails health check → K8s stop routing. Recovery từ replica hoặc backup |
| Milvus down | Graceful degradation → Fulltext Search only |
| Elasticsearch down | Graceful degradation → Vector Search only |
| MinIO down | Upload rejected (HTTP 503). Existing documents vẫn query được (từ index) |
| Redis down | Rate limiting disabled. Queue functions degraded. Tasks retry từ PostgreSQL state |

---

## 7. Error Monitoring & Debugging

### 7.1 Error Dashboard

Admin monitoring dashboard hiển thị:

| Metric | Mô tả |
|--------|-------|
| Error rate (5m) | Tỷ lệ lỗi trong 5 phút gần nhất (%) |
| Error breakdown | Phân loại lỗi theo error_code, service, step |
| DLQ size | Số documents trong Dead Letter Queue |
| Circuit breaker status | Trạng thái circuit breaker cho từng dependency |
| P50/P95 latency | Latency trung bình và percentile 95 |
| Retry rate | Số retries per minute |

### 7.2 Debug Flow

```
1. User báo lỗi → Lấy correlation_id từ error response
2. Admin tra cứu audit logs: GET /api/v1/admin/audit-logs?correlation_id={corr_id}
3. Admin tra cứu application logs theo correlation_id
4. Xác định step lỗi, error type, và root cause
5. Nếu cần → retry document / escalate to engineering
```

---

## 8. Tài liệu liên quan

| Tài liệu | Mô tả |
|-----------|-------|
| [01_rbac_permission.md](01_rbac_permission.md) | RBAC — quyền retry, DLQ review |
| [02_data_governance.md](02_data_governance.md) | Data Governance — document lifecycle khi fail |
| [03_audit_logging.md](03_audit_logging.md) | Audit Logging — structured logging format, correlation ID |
| [04_quota_rate_limiting.md](04_quota_rate_limiting.md) | Quota — error response khi vượt quota/rate limit |
| [06_user_lifecycle.md](06_user_lifecycle.md) | User Lifecycle — error handling khi offboarding |
| [../02_System_Architecture/03_api_design.md](../02_System_Architecture/03_api_design.md) | API Design — error response format |
