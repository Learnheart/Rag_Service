---
name: architecture-code-reviewer
description: >
  Tự động đánh giá toàn bộ codebase RAG Service QuickWin so với tài liệu kiến trúc, tạo report chi tiết
  theo từng level từ high-level đến low-level. Sử dụng skill này bất cứ khi nào user yêu cầu: review code
  theo kiến trúc, kiểm tra code có mapping đúng với architecture docs không, audit codebase, đánh giá
  technical debt, tìm hidden bugs, phân tích performance issues, hoặc bất kỳ dạng code review nào liên
  quan đến tài liệu thiết kế. Cũng trigger khi user nói "review code", "kiểm tra code", "audit",
  "architecture compliance", "code quality report", "technical review", hoặc đề cập đến việc so sánh
  code với docs/specs/design documents.
---

# Architecture Code Reviewer — RAG Service QuickWin

Skill giúp Claude Code tự động đánh giá toàn bộ codebase RAG Service QuickWin so với tài liệu kiến trúc,
tạo report chi tiết với 4 trụ cột đánh giá chính. Được tùy chỉnh cho tech stack FastAPI + PostgreSQL +
Milvus + Elasticsearch + MinIO + Redis + Celery trên nền Kubernetes.

## Workflow tổng quan

Quy trình review đi từ **high-level → low-level** qua 5 phase:

```
Phase 0: Discovery     → Thu thập context (docs + codebase structure)
Phase 1: Architecture  → So sánh kiến trúc layered FastAPI vs thực tế code
Phase 2: Logic         → Kiểm tra business logic RAG (KB, documents, pipeline, quota, audit)
Phase 3: Hidden Issues → Tìm bugs ẩn trong async Python, SQLAlchemy sessions, file upload
Phase 4: Performance   → Phân tích PostgreSQL queries, Milvus search, ES queries, Redis caching, Celery tasks
Phase 5: Report        → Tổng hợp báo cáo chi tiết
```

---

## Phase 0 — Discovery (Bắt buộc làm đầu tiên)

Trước khi review bất kỳ dòng code nào, phải thu thập đủ context từ tài liệu dự án.

### 0.1 Đọc tài liệu kiến trúc dự án

Tài liệu kiến trúc của RAG Service QuickWin nằm ở các vị trí cố định:

```bash
# Tài liệu nguồn chính (source of truth)
cat 00-project-brief-v2.md | head -200

# Tài liệu kiến trúc hệ thống
cat docs/02_System_Architecture/01_high_level_architecture.md
cat docs/02_System_Architecture/03_api_design.md

# Tài liệu data models & pipeline
cat docs/03_Data_Integration/01_data_models.md
cat docs/03_Data_Integration/02_ingestion_pipeline.md
cat docs/03_Data_Integration/03_retrieval_pipeline.md
cat docs/03_Data_Integration/04_content_segmentation.md
cat docs/03_Data_Integration/05_storage_architecture.md
cat docs/03_Data_Integration/06_embedding_strategy.md

# Tài liệu business logic
cat docs/01_Business_Logic/01_prd.md
cat docs/01_Business_Logic/02_user_personas.md
cat docs/01_Business_Logic/03_user_stories.md

# Tài liệu security & governance
cat docs/04_Security_Tiers/01_rbac_permission.md
cat docs/04_Security_Tiers/02_data_governance.md
cat docs/04_Security_Tiers/03_audit_logging.md
cat docs/04_Security_Tiers/04_quota_rate_limiting.md
cat docs/04_Security_Tiers/05_error_handling.md
cat docs/04_Security_Tiers/06_user_lifecycle.md

# Roadmap & planning
cat docs/05_POC_&_Roadmap/01_phase_planning.md
cat docs/PROGRESS.md
```

### 0.2 Map codebase structure

```bash
# Xem cấu trúc tổng quan
find . -maxdepth 3 -type d \
  ! -path '*/__pycache__/*' \
  ! -path '*/.git/*' \
  ! -path '*/.venv/*' \
  ! -path '*/venv/*' \
  ! -path '*/.mypy_cache/*' | sort | head -80

# Đếm files Python
find . -name "*.py" -type f \
  ! -path '*/__pycache__/*' \
  ! -path '*/.git/*' \
  ! -path '*/.venv/*' | wc -l

# Xem config files quan trọng
ls -la pyproject.toml alembic.ini docker-compose*.yml \
  Dockerfile* .env.example .gitignore 2>/dev/null

# Xem cấu trúc app/
find app/ -name "*.py" -type f ! -path '*/__pycache__/*' | sort

# Xem cấu trúc tests/
find tests/ -name "*.py" -type f ! -path '*/__pycache__/*' | sort

# Xem Alembic migrations
find alembic/ -name "*.py" -type f | sort
```

### 0.3 Hiểu kiến trúc layered của dự án

Dự án RAG Service QuickWin sử dụng kiến trúc layered:

```
app/
├── api/v1/          → FastAPI routers (endpoints, request handling)
│   ├── auth.py      → Authentication endpoints (login, register)
│   ├── knowledge_bases.py → KB CRUD endpoints
│   └── documents.py → Document management endpoints
├── services/        → Business logic layer
│   ├── auth.py      → Authentication service (JWT, bcrypt)
│   ├── knowledge_base.py → KB business logic
│   ├── document.py  → Document management logic
│   ├── quota.py     → Quota enforcement
│   ├── audit.py     → Audit logging
│   └── minio_client.py → MinIO file storage
├── models/          → SQLAlchemy ORM models (database layer)
│   ├── base.py      → Base model class
│   ├── user.py      → User model
│   ├── knowledge_base.py → KnowledgeBase model
│   ├── document.py  → Document model
│   ├── chunk.py     → Chunk model (content segmentation)
│   ├── pipeline.py  → Pipeline model (ingestion/retrieval)
│   └── audit.py     → AuditLog model
├── schemas/         → Pydantic validation schemas
│   ├── auth.py      → Auth request/response schemas
│   ├── knowledge_base.py → KB schemas
│   ├── document.py  → Document schemas
│   └── common.py    → Shared schemas
├── core/            → Cross-cutting concerns
│   ├── security.py  → JWT token handling
│   ├── dependencies.py → FastAPI dependency injection
│   └── exceptions.py → Custom exception classes
├── config.py        → Application configuration (Pydantic Settings)
├── database.py      → Async SQLAlchemy engine & session
└── main.py          → FastAPI app initialization
```

Với mỗi file tài liệu, trích xuất:
- **Kiến trúc tổng thể**: Modular monolith với kiến trúc layered (API → Service → Model)
- **Các layer/component chính**: api/v1, services, models, schemas, core
- **Data flow**: Request → Router → Dependency Injection → Service → ORM Model → PostgreSQL/Milvus/MinIO
- **Tech stack**: FastAPI, PostgreSQL (asyncpg), Milvus 2.3+, Elasticsearch 8.x, MinIO, Redis 7+, Celery
- **Auth flow**: JWT (HS256) + bcrypt password hashing + OAuth2 skeleton (Google/GitHub)
- **Constraints**: Naming conventions, RBAC roles, quota limits, audit logging requirements

---

## Phase 1 — Architecture Compliance (High-Level)

Đọc file `references/review-checklist.md` để lấy checklist chi tiết cho phase này.

So sánh **tài liệu kiến trúc nói gì** vs **code thực tế là gì**. Kiểm tra theo thứ tự:

### 1.1 Structural Compliance — Kiến trúc layered FastAPI

- Folder structure `app/` có đúng pattern `api/v1/ → services/ → models/` không?
- Mỗi router trong `api/v1/` có tương ứng đúng 1 service trong `services/` không?
- Mỗi service có tương ứng đúng 1 model trong `models/` không?
- Schemas trong `schemas/` có mapping đúng với các endpoints không?
- Core utilities (`core/`) có chỉ chứa cross-cutting concerns không?
- Có module nào tồn tại trong code nhưng không có trong tài liệu kiến trúc không?

### 1.2 Dependency Direction

Dependencies phải chảy đúng hướng: `api/v1/ → services/ → models/`

```bash
# Kiểm tra api layer KHÔNG được import trực tiếp từ models (phải qua services)
grep -rn "from app.models\|import app.models" app/api/ --include="*.py" | head -20

# Kiểm tra models KHÔNG được import từ services hoặc api
grep -rn "from app.services\|from app.api" app/models/ --include="*.py" | head -20

# Kiểm tra circular imports
grep -rn "^from app\.\|^import app\." app/ --include="*.py" | \
  awk -F: '{print $1 " -> " $0}' | head -40
```

### 1.3 Tech Stack Alignment

- Code có dùng đúng FastAPI (không Flask, Django) không?
- Database dùng SQLAlchemy async với asyncpg driver không?
- Alembic cho migrations không?
- Pydantic v2 cho schemas không?
- JWT dùng python-jose hoặc PyJWT không?
- Password hashing dùng bcrypt (passlib) không?

```bash
# Kiểm tra dependencies trong pyproject.toml
cat pyproject.toml | grep -A 100 "\[project.dependencies\]\|\[tool.poetry.dependencies\]"
```

### 1.4 API Contract Compliance

- API endpoints trong `api/v1/` có match với `docs/02_System_Architecture/03_api_design.md` không?
- Request/Response schemas (Pydantic) có đúng theo thiết kế không?
- HTTP methods có đúng convention (GET, POST, PUT, PATCH, DELETE) không?
- Error response format có consistent không?
- Versioning `/api/v1/` có được enforce không?
- JWT authentication flow có đúng như tài liệu mô tả không?

### 1.5 Data Model Compliance

- SQLAlchemy models có match với ER diagram trong `docs/03_Data_Integration/01_data_models.md` không?
- Relationships (User → KnowledgeBase → Document → Chunk) có đúng không?
- Indexes có match với tài liệu không?
- Alembic migrations có phản ánh đúng schema hiện tại không?

**Output cho Phase 1**: Bảng mapping giữa docs và code thực tế, đánh dấu Compliant / Partial / Violation cho từng item.

---

## Phase 2 — Logic Correctness (Mid-Level)

### 2.1 Knowledge Base CRUD

- KB creation flow: user tạo KB → lưu PostgreSQL → tạo collection Milvus (nếu có)
- KB update: chỉ owner hoặc admin được update
- KB delete: cascade delete documents, chunks, audit logs
- KB listing: phân trang, filter theo user, search theo tên
- RBAC enforcement: user chỉ thấy KB của mình (trừ admin)

### 2.2 Document Management

- Upload flow: file → MinIO storage → metadata PostgreSQL → trigger ingestion pipeline
- Supported formats: PDF, DOCX, TXT, MD (theo tài liệu)
- File size limits và quota enforcement
- Document status transitions: `pending → processing → completed → failed`
- Delete: xoá file MinIO + metadata PostgreSQL + chunks + vectors Milvus

### 2.3 Ingestion Pipeline

- Content extraction từ documents (PDF parsing, DOCX parsing)
- Chunking strategy: chunk size, overlap, metadata preservation
- Embedding generation: model nào, dimensions, batch processing
- Vector storage: Milvus collection schema, index type, similarity metric
- Fulltext indexing: Elasticsearch document structure
- Celery task orchestration: task chains, retry logic, error handling

### 2.4 Retrieval Pipeline

- Query processing: user query → embedding → vector search Milvus
- Hybrid search: vector search + fulltext search Elasticsearch
- Reranking: cross-encoder hoặc reciprocal rank fusion
- Context assembly: chunks → formatted context cho LLM
- RBAC filtering: chỉ trả về kết quả từ KB user có quyền

### 2.5 Quota Enforcement

- Quota limits per user: số KB, số documents, storage size
- Quota checking trước khi thực hiện operations
- Quota tracking: tăng/giảm khi tạo/xoá resources
- Quota rules theo tài liệu `docs/04_Security_Tiers/04_quota_rate_limiting.md`

### 2.6 Audit Logging

- Mọi mutation operations phải được log
- Audit log format: who, what, when, where, result
- Audit log storage: PostgreSQL table `audit_logs`
- Compliance với `docs/04_Security_Tiers/03_audit_logging.md`

### 2.7 Error Handling

- Custom exception classes trong `core/exceptions.py`
- Exception handlers trong FastAPI middleware
- Error response format chuẩn
- Logging strategy (structured logging)
- Compliance với `docs/04_Security_Tiers/05_error_handling.md`

**Output cho Phase 2**: Danh sách findings theo severity (Critical / Major / Minor / Info),
mỗi finding kèm file path, line number, mô tả vấn đề, và suggestion.

---

## Phase 3 — Hidden Issues & Bug Detection (Low-Level)

Đọc file `references/patterns-catalog.md` để biết các anti-patterns cần tìm.

### 3.1 Async/Await Correctness

- Có gọi sync functions trong async context không? (blocking event loop)
- SQLAlchemy async session có được dùng đúng cách không?
- Có `await` bị thiếu khi gọi coroutine không?
- File I/O có dùng `aiofiles` thay vì `open()` synchronous không?
- MinIO operations có được wrap trong `run_in_executor` nếu dùng sync SDK không?
- Celery tasks có tách riêng sync/async đúng cách không?

```bash
# Tìm sync file I/O trong async functions
grep -rn -B5 "open(" app/ --include="*.py" | grep -E "async def|await" | head -20

# Tìm missing await
grep -rn "async def\|await " app/ --include="*.py" | head -40
```

### 3.2 SQLAlchemy Session Management

- Async sessions có được dùng qua dependency injection (`get_db`) không?
- Sessions có bị leak (không close/commit/rollback) không?
- Transaction boundaries có đúng không?
- Có lazy loading trong async context không? (gây `MissingGreenlet` error)
- Relationship loading strategy: `selectinload`, `joinedload` có đúng không?

```bash
# Kiểm tra session usage
grep -rn "AsyncSession\|get_db\|session\." app/ --include="*.py" | head -30

# Tìm lazy loading risks
grep -rn "relationship(" app/models/ --include="*.py" | grep -v "lazy=" | head -20
```

### 3.3 File Upload & MinIO Operations

- File upload có size limit không?
- Có validate file type trước khi upload không?
- MinIO bucket có được tạo nếu chưa tồn tại không?
- File paths có được sanitize không? (path traversal attacks)
- Temporary files có được cleanup không?

### 3.4 Security Vulnerabilities

- JWT secret có bị hardcode không?
- Password hashing có dùng bcrypt đúng cách không?
- SQL injection: có raw SQL queries không được parameterized không?
- RBAC: có endpoint nào thiếu auth middleware không?
- CORS configuration có đúng không?
- Rate limiting có được implement không?

```bash
# Kiểm tra hardcoded secrets
grep -rn -iE "(password|secret|api.?key|access.?token|private.?key)\s*[:=]\s*['\"][^'\"]{8,}" \
  --include="*.py" --include="*.env" --include="*.yml" --include="*.yaml" \
  . 2>/dev/null | grep -v ".git" | grep -v __pycache__ | head -20

# Kiểm tra raw SQL
grep -rn "text(\|execute(\|raw_sql\|\.exec(" app/ --include="*.py" | head -20

# Kiểm tra endpoints thiếu auth dependency
grep -rn "@router\." app/api/ --include="*.py" | grep -v "dependencies\|Depends" | head -20
```

### 3.5 Error Handling Gaps

- Có bare `except:` blocks không?
- Có `except Exception` mà chỉ `pass` hoặc `print` không?
- Celery tasks có proper retry/error handling không?
- External service calls (MinIO, Milvus, Elasticsearch) có try-except không?

```bash
# Tìm bare except
grep -rn "except:" app/ --include="*.py" | head -20

# Tìm except chỉ pass
grep -rn -A1 "except" app/ --include="*.py" | grep -B1 "pass" | head -20
```

### 3.6 Resource Leaks

- Database connections có được return to pool không?
- File handles có được close (context managers `with`) không?
- HTTP connections (httpx, aiohttp) có timeout và proper close không?
- Celery connections có được quản lý đúng không?

**Output cho Phase 3**: Bảng risk matrix (Likelihood x Impact), mỗi issue kèm
reproduction scenario tiềm năng.

---

## Phase 4 — Performance Analysis

### 4.1 PostgreSQL Query Patterns

- N+1 query patterns trong SQLAlchemy: loop qua relationships mà không eager load
- Missing indexes cho các trường thường xuyên query/filter
- `SELECT *` thay vì chọn columns cần thiết
- Pagination: offset-based vs cursor-based cho large datasets
- Connection pool sizing (asyncpg pool)
- Slow query potential: complex JOINs, subqueries

```bash
# Tìm potential N+1 patterns
grep -rn "for.*in.*\.\(all\|scalars\)" app/ --include="*.py" | head -20

# Tìm query patterns
grep -rn "select(\|query(\|filter\|where(" app/ --include="*.py" | head -30

# Kiểm tra relationship loading
grep -rn "selectinload\|joinedload\|subqueryload\|lazyload" app/ --include="*.py" | head -20
```

### 4.2 Milvus Vector Search Optimization

- Collection schema: vector dimensions phải match embedding model
- Index type: IVF_FLAT, IVF_SQ8, HNSW — chọn đúng cho use case
- Search parameters: `nprobe`, `ef` có được tune không?
- Batch insert vs single insert cho embeddings
- Connection pooling cho Milvus client

### 4.3 Elasticsearch Query Optimization

- Mapping có đúng field types không?
- Analyzers cho tiếng Việt (nếu cần)
- Query patterns: match vs term vs bool queries
- Pagination: search_after cho deep pagination
- Index settings: number of shards, replicas

### 4.4 Redis Caching Strategy

- Cache keys có naming convention không?
- TTL có hợp lý không?
- Cache invalidation strategy khi data thay đổi
- Có cache stampede protection không?
- Redis connection pooling

### 4.5 Celery Task Optimization

- Task serialization: JSON vs pickle (security implications)
- Task routing: different queues cho different task types
- Retry strategy: max_retries, retry_backoff
- Result backend configuration
- Prefetch multiplier và concurrency settings
- Long-running tasks có proper timeouts không?

```bash
# Kiểm tra Celery task definitions
grep -rn "@celery\.\|@app.task\|@shared_task" . --include="*.py" | head -20

# Kiểm tra task retry configuration
grep -rn "retry\|max_retries\|retry_backoff" . --include="*.py" | head -20
```

### 4.6 Memory & CPU

- Có load toàn bộ file vào memory khi xử lý documents lớn không?
- Embedding generation có batch processing không?
- Large result sets có streaming/pagination không?
- Background tasks có proper resource limits không?

### 4.7 Async I/O Efficiency

- Có sequential awaits cho independent operations không? (nên dùng `asyncio.gather`)
- HTTP client reuse (httpx.AsyncClient session)
- Database session sharing trong cùng request

```bash
# Tìm sequential awaits có thể parallelize
grep -rn -A1 "await " app/ --include="*.py" | grep -B1 "await " | head -20
```

**Output cho Phase 4**: Danh sách performance concerns xếp theo estimated impact
(High/Medium/Low), kèm recommended fix.

---

## Phase 5 — Report Generation

Sau khi hoàn thành Phase 1-4, tổng hợp toàn bộ findings thành report.
Đọc file `references/report-template.md` để lấy template chuẩn cho report.

Report phải được tạo dưới dạng **Markdown file** và lưu vào output.

### Cấu trúc report bắt buộc:

```
# Architecture Code Review Report — RAG Service QuickWin
## Metadata (project, date, reviewer, scope, tech stack)
## Executive Summary (tóm tắt 1 đoạn cho leadership đọc)
## Overall Health Score (điểm tổng /100)
## Detailed Findings
  ### Level 1: Architecture Compliance (layered FastAPI)
  ### Level 2: Logic Correctness (RAG business logic)
  ### Level 3: Hidden Issues (async, sessions, security)
  ### Level 4: Performance (PostgreSQL, Milvus, ES, Redis, Celery)
  ### RAG Pipeline Compliance (ingestion + retrieval)
  ### Vector DB Alignment (Milvus schema vs embedding model)
## Risk Matrix (tổng hợp tất cả issues theo severity x likelihood)
## Recommendations (top 10 actions nên làm, xếp theo priority)
## Appendix (raw data, file lists, dependency graphs nếu có)
```

### Health Score Calculation

Tính điểm tổng dựa trên:
- Architecture Compliance: 30 điểm
- Logic Correctness: 30 điểm
- Hidden Issues (inverse — càng ít issues càng cao điểm): 20 điểm
- Performance: 20 điểm

Mỗi finding trừ điểm theo severity:
- Critical: -10
- Major: -5
- Minor: -2
- Info: -0

Điểm tối thiểu = 0. Report phải giải thích rõ cách tính.

---

## Lưu ý quan trọng

- **Không review generated code**: Bỏ qua `__pycache__`, `.venv`, `venv`, `.mypy_cache`, `alembic/versions/` (trừ khi cần kiểm tra migration logic)
- **Ưu tiên business-critical paths**: Review kỹ hơn ở authentication, document upload, ingestion pipeline, retrieval pipeline, quota enforcement
- **Mỗi finding phải actionable**: Không chỉ nêu vấn đề mà phải gợi ý cách fix
- **Respect existing decisions**: Nếu tài liệu giải thích tại sao chọn approach X, không flag đó là violation
- **RAG-specific checks**: Luôn kiểm tra embedding dimensions consistency, chunk size/overlap hợp lý, vector index configuration
- **Tài liệu tiếng Việt**: Report viết bằng tiếng Việt có dấu chuẩn, code samples giữ nguyên tiếng Anh
- Khi không chắc chắn một pattern là bug hay intentional, đánh dấu là "Needs Clarification"
  thay vì tự ý phán xét.

## Keywords
code review, architecture review, audit codebase, technical review, architecture compliance,
code quality, hidden bugs, performance analysis, kiểm tra code, đánh giá kiến trúc,
review code, technical debt, mapping code với docs, code audit, RAG review, pipeline review,
vector search review, FastAPI review, SQLAlchemy review
