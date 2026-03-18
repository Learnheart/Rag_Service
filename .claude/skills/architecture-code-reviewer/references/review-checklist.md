# Review Checklist — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

Checklist này được dùng trong Phase 1-4 của quy trình review.
Với mỗi item, đánh giá: ✅ Pass | ⚠️ Warning | ❌ Fail | ⏭️ N/A

---

## 1. Architecture Compliance Checklist

### 1.1 Structural Compliance — Kiến trúc Layered FastAPI

- [ ] Folder structure `app/` tuân thủ pattern layered: `api/v1/`, `services/`, `models/`, `schemas/`, `core/`
- [ ] Mỗi router trong `api/v1/` có service tương ứng trong `services/`
- [ ] Mỗi entity trong `models/` có schema tương ứng trong `schemas/`
- [ ] `core/` chỉ chứa cross-cutting concerns (security, dependencies, exceptions)
- [ ] `config.py` quản lý tất cả application settings qua Pydantic `BaseSettings`
- [ ] `database.py` quản lý async engine và session factory
- [ ] `main.py` chỉ chứa app initialization, middleware, và router includes
- [ ] Không có "orphan" modules (code tồn tại nhưng không thuộc layer nào trong docs)
- [ ] Không có "phantom" modules (docs mô tả nhưng code chưa implement)
- [ ] Entry point `main.py` match với docs mô tả

### 1.2 FastAPI Route Structure Compliance

- [ ] Tất cả routes nằm trong `app/api/v1/`
- [ ] URL prefix tuân thủ `/api/v1/{resource}`
- [ ] Router sử dụng `APIRouter` với `prefix` và `tags` đúng
- [ ] Mỗi endpoint có `response_model` được khai báo (Pydantic schema)
- [ ] Status codes đúng convention: 200 (GET), 201 (POST create), 204 (DELETE), 422 (validation error)
- [ ] Path parameters dùng UUID cho resource IDs
- [ ] Query parameters cho filtering, pagination, sorting

### 1.3 Dependency Direction

- [ ] `api/v1/` chỉ import từ `services/`, `schemas/`, `core/`
- [ ] `services/` chỉ import từ `models/`, `schemas/`, `core/`, `config`
- [ ] `models/` KHÔNG import từ `services/` hoặc `api/`
- [ ] `schemas/` KHÔNG import từ `models/`, `services/`, hoặc `api/`
- [ ] `core/` KHÔNG import từ `api/` hoặc `services/` (trừ type hints)
- [ ] Không có circular dependencies giữa các modules
- [ ] External libraries (MinIO, Milvus, Elasticsearch) được wrap trong service layer

Cách kiểm tra:

```bash
# API layer không import trực tiếp từ models
grep -rn "from app.models" app/api/ --include="*.py" | head -20

# Models không import từ services hoặc api
grep -rn "from app.services\|from app.api" app/models/ --include="*.py" | head -20

# Schemas không import từ models
grep -rn "from app.models" app/schemas/ --include="*.py" | head -20
```

### 1.4 SQLAlchemy Model Compliance

- [ ] Tất cả models kế thừa từ `Base` class trong `models/base.py`
- [ ] Models sử dụng `Mapped[]` và `mapped_column()` (SQLAlchemy 2.0 style)
- [ ] Relationships được khai báo đúng (ForeignKey, relationship, back_populates)
- [ ] User → KnowledgeBase: 1:N relationship đúng
- [ ] KnowledgeBase → Document: 1:N relationship đúng
- [ ] Document → Chunk: 1:N relationship đúng
- [ ] Indexes match với ER diagram trong `docs/03_Data_Integration/01_data_models.md`
- [ ] Columns có đúng types, nullable, defaults theo tài liệu
- [ ] Soft delete pattern (nếu có) được implement nhất quán
- [ ] Timestamps (created_at, updated_at) có trên tất cả models

### 1.5 Pydantic Schema Compliance

- [ ] Schemas sử dụng Pydantic v2 (`model_config = ConfigDict(...)`)
- [ ] Mỗi entity có tối thiểu: `Create`, `Update`, `Response` schemas
- [ ] `Response` schema không expose sensitive fields (password_hash, internal IDs không cần thiết)
- [ ] Validation rules (min/max length, regex patterns, enums) match với business rules
- [ ] `from_attributes = True` cho schemas cần đọc từ ORM models
- [ ] Optional fields dùng `Optional[]` hoặc `| None` đúng cách

### 1.6 Dependency Injection (FastAPI Depends)

- [ ] Database session inject qua `Depends(get_db)` — không tạo session thủ công
- [ ] Current user inject qua `Depends(get_current_user)` hoặc tương tự
- [ ] Service instances inject qua dependencies (không tạo thủ công trong route)
- [ ] Shared dependencies không giữ state giữa các requests
- [ ] Dependencies có proper type hints

### 1.7 Async/Await Compliance

- [ ] Tất cả route handlers là `async def` (không `def` synchronous)
- [ ] Database operations dùng `AsyncSession`
- [ ] Không gọi sync blocking I/O trong async context
- [ ] File I/O dùng `aiofiles` hoặc `run_in_executor`
- [ ] HTTP client dùng `httpx.AsyncClient` (không `requests`)
- [ ] MinIO SDK operations được wrap đúng cách cho async

### 1.8 Tech Stack Compliance

- [ ] Framework: FastAPI (không Flask, Django)
- [ ] ORM: SQLAlchemy 2.0+ async
- [ ] Database: PostgreSQL via asyncpg
- [ ] Migrations: Alembic
- [ ] Schemas: Pydantic v2
- [ ] Auth: JWT (python-jose hoặc PyJWT) + bcrypt (passlib)
- [ ] Task Queue: Celery + Redis
- [ ] File Storage: MinIO SDK
- [ ] Vector DB: pymilvus (Milvus SDK)
- [ ] Fulltext Search: elasticsearch-py (async)

---

## 2. Logic Correctness Checklist

### 2.1 RAG Pipeline Compliance — Ingestion

- [ ] Document upload → MinIO storage flow hoàn chỉnh
- [ ] Content extraction hỗ trợ đúng formats (PDF, DOCX, TXT, MD)
- [ ] Chunking strategy match với `docs/03_Data_Integration/04_content_segmentation.md`
- [ ] Embedding generation: model, dimensions, batch size đúng tài liệu
- [ ] Vector insertion vào Milvus: collection schema đúng
- [ ] Fulltext indexing vào Elasticsearch: mapping đúng
- [ ] Pipeline status tracking: pending → processing → completed → failed
- [ ] Error handling cho mỗi bước pipeline
- [ ] Celery task orchestration cho pipeline

### 2.2 RAG Pipeline Compliance — Retrieval

- [ ] Query → embedding conversion đúng model
- [ ] Vector search Milvus: parameters (top_k, metric_type) đúng
- [ ] Fulltext search Elasticsearch: query structure đúng
- [ ] Hybrid search: kết hợp vector + fulltext đúng strategy
- [ ] Reranking (nếu có): cross-encoder hoặc RRF đúng
- [ ] RBAC filtering: chỉ trả kết quả từ KB user có quyền
- [ ] Response formatting: chunks → context đúng format

### 2.3 RBAC & Authorization Compliance

- [ ] Role definitions match với `docs/04_Security_Tiers/01_rbac_permission.md`
- [ ] Mỗi endpoint có authorization check phù hợp
- [ ] User chỉ access được resources của mình (trừ admin)
- [ ] Admin có full access
- [ ] Role assignment flow đúng
- [ ] Token-based auth: JWT payload chứa đúng claims (user_id, role, exp)

### 2.4 Audit Logging Compliance

- [ ] Tất cả mutation operations (CREATE, UPDATE, DELETE) được log
- [ ] Audit log chứa đủ thông tin: user_id, action, resource_type, resource_id, timestamp
- [ ] Audit log match format trong `docs/04_Security_Tiers/03_audit_logging.md`
- [ ] Audit log không chứa sensitive data (passwords, tokens)
- [ ] Audit log queryable cho admin

### 2.5 Quota Enforcement Compliance

- [ ] Quota limits match với `docs/04_Security_Tiers/04_quota_rate_limiting.md`
- [ ] Quota check trước khi tạo KB, upload document
- [ ] Quota tracking: increment khi tạo, decrement khi xoá
- [ ] Quota exceeded → proper error response (HTTP 429 hoặc 403)
- [ ] Rate limiting cho API endpoints (nếu quy định)

### 2.6 Service Layer Responsibility

- [ ] Business logic NẰM TRONG service layer (không trong router hoặc model)
- [ ] Service methods có single responsibility
- [ ] Service methods có proper error handling
- [ ] Service methods return DTOs/schemas (không return ORM models ra ngoài)
- [ ] Service methods có proper logging

### 2.7 Error Handling

- [ ] Custom exceptions trong `core/exceptions.py` cho mỗi error case
- [ ] FastAPI exception handlers cho custom exceptions
- [ ] Error responses có format chuẩn: `{"detail": "...", "error_code": "..."}`
- [ ] Match với `docs/04_Security_Tiers/05_error_handling.md`
- [ ] Không expose stack traces trong production
- [ ] Proper HTTP status codes cho mỗi error type

### 2.8 Edge Cases

- [ ] Null/None handling cho optional fields
- [ ] Empty collections handling (trả về `[]` không phải error)
- [ ] Boundary values: file size = 0, empty document, KB không có documents
- [ ] Concurrent access: 2 users cùng update 1 KB
- [ ] Unicode/tiếng Việt handling trong document content và search
- [ ] Large file upload handling (streaming, không load toàn bộ vào memory)

---

## 3. Hidden Issues Checklist

### 3.1 Async/Await Issues

- [ ] Không có sync blocking calls trong async context (file I/O, CPU-heavy, sync HTTP)
- [ ] `await` không bị thiếu khi gọi coroutine
- [ ] Không có `asyncio.run()` bên trong async function
- [ ] `asyncio.gather()` cho independent async operations
- [ ] Proper exception handling trong async tasks
- [ ] Event loop không bị block bởi long-running sync operations

### 3.2 SQLAlchemy Async Session Issues

- [ ] Sessions KHÔNG bị leak (không close/commit/rollback)
- [ ] Không lazy loading trong async context (gây `MissingGreenlet`)
- [ ] Relationships dùng eager loading: `selectinload()`, `joinedload()`
- [ ] Transaction boundaries rõ ràng (commit sau khi hoàn thành, rollback khi error)
- [ ] Session không được share giữa các tasks/threads
- [ ] Expire_on_commit handling đúng

### 3.3 Security

- [ ] JWT secret KHÔNG hardcode (lấy từ environment variable)
- [ ] Password hashing dùng bcrypt với proper cost factor
- [ ] SQL injection prevention: dùng ORM hoặc parameterized queries
- [ ] File upload: validate file type, size, tên file (path traversal)
- [ ] CORS configuration: không allow `*` trong production
- [ ] Authentication middleware trên tất cả protected endpoints
- [ ] Rate limiting cho login endpoint (brute force protection)
- [ ] `.env` file trong `.gitignore`
- [ ] Dependency vulnerabilities: `pip audit`

```bash
# Kiểm tra dependency vulnerabilities
pip audit 2>/dev/null || true
```

### 3.4 Resource Management

- [ ] Database connections return to pool (async session context manager)
- [ ] File handles close đúng (dùng `with` statement hoặc `async with`)
- [ ] MinIO client connections managed properly
- [ ] Milvus connections managed properly
- [ ] Elasticsearch connections managed properly
- [ ] Redis connections managed properly
- [ ] Temporary files cleanup sau processing
- [ ] Celery task results cleanup (result backend expiry)

### 3.5 Type Safety

- [ ] Type hints trên tất cả function signatures
- [ ] Không có `# type: ignore` không cần thiết
- [ ] Generic types được constrain đúng
- [ ] Optional types được check trước khi dùng
- [ ] mypy/pyright compatible

---

## 4. Performance Checklist

### 4.1 PostgreSQL

- [ ] Không có N+1 query patterns (eager loading cho relationships)
- [ ] Indexes cho các fields thường xuyên query (user_id, knowledge_base_id, status)
- [ ] Large result sets có pagination (limit/offset hoặc cursor-based)
- [ ] Không có `SELECT *` — chỉ select columns cần thiết
- [ ] Connection pool configured đúng (asyncpg pool_size)
- [ ] Batch operations cho bulk inserts (chunks, embeddings)
- [ ] Proper use of `select()` vs `query()` (SQLAlchemy 2.0 style)

### 4.2 Milvus Vector Search

- [ ] Vector dimensions match embedding model output
- [ ] Index type phù hợp (HNSW cho low-latency, IVF cho large-scale)
- [ ] Search parameters tuned (ef, nprobe)
- [ ] Batch insert cho embeddings (không insert từng vector)
- [ ] Collection schema có partition key (nếu multi-user)
- [ ] Connection pooling cho Milvus client

### 4.3 Elasticsearch

- [ ] Mapping có đúng field types (text, keyword, date)
- [ ] Analyzers phù hợp cho nội dung (tiếng Việt nếu cần)
- [ ] Bulk indexing cho documents
- [ ] Deep pagination dùng search_after (không offset cho >10k results)
- [ ] Scroll API cho export operations

### 4.4 Redis Caching

- [ ] Cache key naming convention nhất quán
- [ ] TTL hợp lý cho mỗi loại cache
- [ ] Cache invalidation khi data thay đổi
- [ ] Connection pooling cho Redis
- [ ] Serialization format hiệu quả (JSON hoặc msgpack)

### 4.5 Celery Tasks

- [ ] Task serialization: JSON (không pickle — security risk)
- [ ] Task routing: queues riêng cho ingestion vs retrieval vs other
- [ ] Retry strategy: exponential backoff, max_retries hợp lý
- [ ] Task timeouts: soft_time_limit, time_limit
- [ ] Prefetch multiplier configured
- [ ] Result backend expiry configured
- [ ] Long-running tasks có progress tracking

### 4.6 Async I/O Efficiency

- [ ] `asyncio.gather()` cho independent operations
- [ ] HTTP client session reuse (không tạo mới mỗi request)
- [ ] Streaming response cho large file downloads
- [ ] Background tasks (FastAPI `BackgroundTasks`) cho non-critical operations
- [ ] Connection multiplexing cho external services
