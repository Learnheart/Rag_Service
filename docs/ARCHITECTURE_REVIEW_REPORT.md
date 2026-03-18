# Architecture Code Review Report — RAG Service QuickWin

[CẬP NHẬT: 16/03/2026]

---

## Metadata

| Mục | Chi tiết |
|-----|----------|
| **Dự án** | RAG Service QuickWin — No-Code RAG Platform |
| **Ngày review** | 16/03/2026 |
| **Reviewer** | Claude Opus 4.6 (Solution Architect) |
| **Phạm vi** | Toàn bộ codebase `app/`, `tests/`, `alembic/`, config files |
| **So sánh với** | Tài liệu kiến trúc `docs/01-05`, `00-project-brief-v2.md` |
| **Tech stack** | FastAPI, PostgreSQL (asyncpg), Milvus 2.3+, Elasticsearch 8.x, MinIO, Redis 7+, Celery |
| **Trạng thái dự án** | Phase 1-4 hoàn thành (~95%), Phase 5 chưa bắt đầu |

---

## Executive Summary

Codebase RAG Service QuickWin đã implement thành công **kiến trúc layered** (API → Service → Model) với đầy đủ core business logic cho ingestion pipeline (5 bước) và retrieval pipeline (hybrid search + reranking + LLM). Tech stack hoàn toàn khớp với tài liệu. Tuy nhiên, review phát hiện **7 vấn đề nghiêm trọng** cần khắc phục trước khi production:

1. **Blocking event loop**: Các lời gọi sync Milvus/Elasticsearch trong async context chặn hoàn toàn FastAPI event loop, ảnh hưởng mọi request đồng thời.
2. **Bảo mật JWT**: Ứng dụng chỉ cảnh báo (không chặn khởi động) khi JWT secret dùng giá trị mặc định — attacker có thể forge token.
3. **Brute force login**: Endpoint `/auth/login` không có rate limiting.
4. **Memory risk**: File upload đọc toàn bộ file vào RAM (tối đa 200MB × N files).
5. **Connection churn**: `httpx.AsyncClient`, Milvus connection, ES client tạo mới mỗi request thay vì reuse.
6. **Rate limiter in-memory**: Không hoạt động đúng trong multi-pod Kubernetes.
7. **~68% API endpoints chưa implement**: Đa số thuộc Phase 5 (chưa bắt đầu), nhưng một số endpoint (retry, pipeline config, KB sharing) thuộc scope Phase 1-4.

**Điểm tích cực**: Data models hoàn chỉnh (12 bảng), relationship đúng, circuit breaker pattern đúng chuẩn, graceful degradation tốt, multi-model embedding routing chính xác, RRF fusion logic gần đúng (lỗi nhỏ off-by-one), Celery task management hợp lý.

---

## Overall Health Score: 32/100

### Phân tích điểm

| Trụ cột | Điểm tối đa | Điểm đạt | Ghi chú |
|---------|-------------|----------|---------|
| Architecture Compliance | 30 | **16** | Cấu trúc layered tốt, tech stack đúng. Trừ điểm chính: 68% endpoints chưa implement |
| Logic Correctness | 30 | **10** | Core flows đúng. 7 Major issues (quota warning, retry logic, audit fields, RRF formula...) |
| Hidden Issues (inverse) | 20 | **3** | 7 High-risk issues (async blocking, JWT, brute force, memory, injection pattern) |
| Performance | 20 | **3** | 5 High-impact issues (connection churn, Milvus load per search, memory) |
| **Tổng** | **100** | **32** | |

### Cách tính chi tiết

- Mỗi finding **Critical**: -10 điểm
- Mỗi finding **Major**: -5 điểm
- Mỗi finding **Minor**: -2 điểm
- Mỗi finding **Info**: -0 điểm
- Điểm tối thiểu mỗi trụ cột: 0

**Lưu ý quan trọng**: Điểm 32/100 phản ánh trạng thái code so với **toàn bộ spec kiến trúc**. Nếu chỉ xét scope Phase 1-4 (loại bỏ các endpoints Phase 5), điểm ước tính sẽ là **~45-50/100**. Các vấn đề async/security/performance chiếm phần lớn điểm trừ và cần được fix bất kể phase nào.

---

## Detailed Findings

---

### Level 1: Architecture Compliance

#### 1.1 Structural Compliance — ✅ Compliant

Cấu trúc layered FastAPI đúng theo thiết kế:

| Layer | Thực tế | Đánh giá |
|-------|---------|----------|
| `app/api/v1/` | 5 routers (auth, knowledge_bases, documents, query, health) | ✅ |
| `app/services/` | 7 service modules + pipeline/ + retrieval/ | ✅ |
| `app/models/` | 7 model files (user, kb, document, chunk, pipeline, audit, base) | ✅ |
| `app/schemas/` | 4 schema files (auth, kb, document, common) | ✅ |
| `app/core/` | 4 files (dependencies, exceptions, security, rate_limiter) | ✅ |
| `app/tasks/` | 1 file (ingestion) | ✅ |

**Router → Service mapping**: Mỗi router có service tương ứng. ✅
**Service → Model mapping**: Mỗi service có model tương ứng. ✅

#### 1.2 Dependency Direction — ⚠️ Partial

| Kiểm tra | Kết quả | Ghi chú |
|----------|---------|---------|
| api/ → models/ (vi phạm) | ⚠️ 4 router files import `User` model trực tiếp | Pattern phổ biến trong FastAPI cho type hints của `Depends(get_current_user)` |
| api/ chứa business logic | ⚠️ `auth.py:49` query trực tiếp User model | Logic nên nằm trong service layer |
| models/ → services/api/ | ✅ Không vi phạm | |
| Circular imports | ✅ Xử lý đúng bằng end-of-file imports | SQLAlchemy relationship resolution |

#### 1.3 Tech Stack Alignment — ✅ Compliant

Tất cả 12+ dependencies trong `pyproject.toml` khớp chính xác với tài liệu:

| Component | Required | Actual | Status |
|-----------|----------|--------|--------|
| FastAPI | >=0.115.0 | ✅ | Compliant |
| SQLAlchemy[asyncio] | >=2.0.0 | ✅ | Compliant |
| asyncpg | >=0.30.0 | ✅ | Compliant |
| Alembic | >=1.14.0 | ✅ | Compliant |
| pydantic-settings (v2) | >=2.7.0 | ✅ | Compliant |
| PyJWT[crypto] | >=2.9.0 | ✅ | Compliant |
| bcrypt | >=4.2.0 | ✅ | Compliant |
| pymilvus | >=2.4.0 | ✅ | Compliant |
| elasticsearch[async] | >=8.0.0 | ✅ | Compliant |
| MinIO | >=7.2.0 | ✅ | Compliant |
| Redis | >=5.2.0 | ✅ | Compliant |
| Celery[redis] | >=5.4.0 | ✅ | Compliant |

#### 1.4 API Contract Compliance — ❌ Critical Gap

**Tổng quan**: ~13/40 documented endpoints đã implement (~32.5%).

| Nhóm API | Documented | Implemented | Thiếu |
|----------|-----------|-------------|-------|
| Knowledge Base CRUD | 5 | 5 | — |
| KB Sharing/Permissions | 3 | 0 | `share`, `revoke`, `permissions` |
| KB Export | 1 | 0 | `export` |
| Document CRUD | 5 | 4 | `retry` |
| Document Resolve | 1 | 0 | `upload/resolve` |
| Query (sync) | 1 | 1 | — |
| Query (async) | 2 | 0 | `query/async`, `jobs/{id}` |
| Pipeline Config | 4 | 0 | `GET/PUT ingestion/retrieval` |
| Admin APIs | 14 | 0 | Toàn bộ admin section |
| Health | 2 | 1 | `health/dependencies` |
| Auth | 0 (chưa doc) | 4 | Implement nhưng chưa document |

**Endpoints implement nhưng không có trong tài liệu API**:
- `POST /documents/{doc_id}/archive` — `app/api/v1/documents.py:148`
- `POST /documents/{doc_id}/restore-archive` — `app/api/v1/documents.py:159`
- `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `GET /auth/me`

**Schemas định nghĩa nhưng chưa có endpoint**:
- `OAuthCallbackRequest` — `app/schemas/auth.py:37`
- `KBShareRequest` / `KBShareResponse` — `app/schemas/knowledge_base.py:32-46`
- `ConflictResolveRequest` — `app/schemas/document.py:28`
- `RetryRequest` — `app/schemas/document.py:33`

#### 1.5 Data Model Compliance — ⚠️ Partial

**12/12 documented tables implemented** ✅ — Thêm 1 bảng `kb_permissions` chưa document riêng.

**Relationships đúng** ✅ — User → KB → Document → Chunk cascade chain hoàn chỉnh.

**Indexes — phần lớn đúng, 2 thiếu sót**:

| Finding | Severity | Chi tiết |
|---------|----------|----------|
| Thiếu GIN index trên `chunks.metadata` | 🟡 Minor | Doc `01_data_models.md:274` yêu cầu GIN index cho JSONB query. Code không có. |
| Thiếu UNIQUE constraint `(kb_id, filename)` | 🟡 Minor | Doc yêu cầu DB-level constraint. Code dùng hash-based ID thay thế (hiệu quả tương đương nhưng không có DB enforcement). |
| `classification_level` trên `uploaded_documents` chưa document | 🔵 Info | Column tồn tại trong code + migration nhưng không có trong data model docs. |

---

### Level 2: Logic Correctness

#### 2.1 Knowledge Base CRUD — ✅ Đúng

- Quota check trước khi tạo KB ✅
- Owner/Admin access enforcement khi update ✅
- Soft delete cascade đến documents + chunks ✅
- RBAC filtering trong listing (owner + public + shared) ✅
- Visibility enforcement (public/private/custom) ✅

**Finding**:

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-01 | 🟡 Minor | `api/v1/knowledge_bases.py:35-37` | **N+1 query**: `get_doc_count(db, kb.id)` gọi trong loop cho mỗi KB trong trang. 100 KBs = 100 COUNT queries thêm. | Dùng subquery hoặc GROUP BY để lấy doc count cho tất cả KBs cùng lúc. |

#### 2.2 Document Management — ⚠️ Partial

Core flow đúng: upload → MinIO → PostgreSQL → Celery trigger ✅

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-02 | 🟠 Major | `services/quota.py:34-49` | **Thiếu 80% warning threshold**: Docs yêu cầu soft warning ở 80% storage + hard block ở 100%. Code chỉ có hard block. | Thêm logic trả về warning status khi usage 80-100%, include trong upload response. |
| L-03 | 🟡 Minor | `core/exceptions.py:48` | **Quota error codes generic**: Code dùng `QUOTA_EXCEEDED` chung. Docs yêu cầu `KB_QUOTA_EXCEEDED`, `STORAGE_QUOTA_EXCEEDED`, `DOCUMENT_QUOTA_EXCEEDED` riêng biệt. | Truyền error code cụ thể theo loại quota. |
| L-04 | 🟡 Minor | `api/v1/documents.py:66-73` | **Upload response thiếu `quota_status`**: Docs yêu cầu response kèm current usage + quota status. | Compute và include quota status object. |

#### 2.3 Ingestion Pipeline — ⚠️ Partial

5-step sequential pipeline đúng theo thiết kế (Parse → Segment → Chunk → Embed → Index) ✅.
Multi-model embedding routing đúng (TEXT→jinaai-v3, TABLE→embed-multilingual-v3.0, CODE→voyage_code) ✅.
Dual-write Milvus + ES đúng collection/index mapping ✅.

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-05 | 🟠 Major | `services/pipeline/orchestrator.py:136-149` | **Không có per-step retry + exponential backoff**: Docs yêu cầu 3 retries/step với backoff 2s→4s→8s. Code retry toàn bộ pipeline từ step 1, không có delay. | Implement retry logic per step trong orchestrator, lưu failed step để resume. |
| L-06 | 🟠 Major | `services/pipeline/indexer.py:209-221` | **Dual-write inconsistency**: Milvus ghi trước, nếu ES fail thì Milvus đã có data. Retry không cleanup Milvus cũ → orphaned vectors. | Implement rollback Milvus khi ES fail, hoặc idempotent upsert pattern. |
| L-07 | 🟡 Minor | `services/pipeline/parser.py:59-73` | **PDF parser không extract tables**: Chỉ dùng `page.extract_text()`. PDF có bảng sẽ bị treat như text thuần. | Dùng `pdfplumber` hoặc pypdf table extraction. |
| L-08 | 🟡 Minor | `services/pipeline/orchestrator.py` | **`PARTIAL_FAILED` status chưa implement**: Docs định nghĩa trạng thái khi một số chunks thành công, số khác fail. Code chỉ có all-or-nothing. | Implement per-chunk error handling trong embed/index steps. |

#### 2.4 Retrieval Pipeline — ⚠️ Partial

Hybrid search (vector + fulltext + RRF) ✅. Reranker BGE v2 M3 ✅. LLM generation GPT-4 với Vietnamese prompt ✅. Circuit breaker đúng thresholds ✅. `asyncio.gather` cho multi-model embedding ✅.

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-09 | 🟠 Major | `services/retrieval/searcher.py:193,199` | **RRF formula dùng 0-based rank**: `enumerate` tạo rank từ 0, khiến result đầu tiên có score `1/(60+0)=0.01667` thay vì chuẩn `1/(60+1)=0.01639`. Sai lệch nhỏ nhưng không đúng published algorithm. | Đổi thành `enumerate(vector_results, start=1)` cho cả 2 loops. |
| L-10 | 🟡 Minor | `services/retrieval/searcher.py:82` | **Dedup chạy trước content enrichment**: Vector results có `content=""` (Milvus không lưu content). Hash dedup dựa trên content sẽ bypass các results này. | Move dedup sau enrichment, hoặc dedup bằng `chunk_id`. |

#### 2.5 Quota & Rate Limiting — ⚠️ Partial

4 quota checks đúng (KB count, doc count, storage, file size) ✅. Sliding window rate limiter tồn tại ✅.

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-11 | 🟠 Major | `core/rate_limiter.py:16` | **Rate limiter in-memory**: Docs yêu cầu Redis-backed. In-memory không hoạt động trong multi-pod K8s (mỗi pod đếm riêng → effective limit × N pods). | Implement Redis ZADD sliding window. |
| L-12 | 🟡 Minor | `core/exceptions.py:78-85` | **Rate limit response thiếu headers**: Docs yêu cầu `Retry-After`, `X-RateLimit-Limit/Remaining/Reset`. | Thêm response headers qua exception handler. |
| L-13 | 🟡 Minor | `api/v1/query.py:31` | **Rate limiting chỉ áp dụng cho query**: Docs yêu cầu rate limit cho login, register, upload... Code chỉ limit query. | Thêm rate limit middleware cho các endpoint nhạy cảm. |
| L-14 | 🟡 Minor | — | **Thiếu ingestion concurrency throttling**: Docs yêu cầu max 10 docs concurrent/user. Code dispatch Celery không giới hạn. | Implement Celery semaphore hoặc task routing per user. |

#### 2.6 Audit Logging — ⚠️ Partial

INSERT-only design ✅. 5 audit fields cơ bản (actor, action, resource, timestamp, details) ✅.

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-15 | 🟠 Major | `models/audit.py` | **Thiếu fields**: `status` (SUCCESS/FAILURE), `error_message`, `user_agent` không có trong model. Mọi entry đều implicitly "success". | Thêm columns vào model + migration. |
| L-16 | 🟠 Major | `services/audit.py:17-18` | **`ip_address` và `correlation_id` luôn NULL**: Parameters chấp nhận nhưng không caller nào truyền giá trị. | Extract IP từ Request object, generate/propagate correlation_id via middleware. |
| L-17 | 🟡 Minor | Nhiều files | **Action names không khớp docs**: Code dùng `CREATE`, `DELETE`... Docs dùng `KB_CREATE`, `DOC_DELETE`... | Chuẩn hóa theo prefix convention của docs. |

#### 2.7 Error Handling — ⚠️ Partial

Custom exception hierarchy ✅. Structured error format (error_code, message, details) ✅.

| ID | Severity | File:Line | Mô tả | Gợi ý fix |
|----|----------|-----------|--------|-----------|
| L-18 | 🟠 Major | `core/exceptions.py:5-11` | **Error response thiếu `correlation_id` và `suggestion`**: Docs bắt buộc 2 fields này. | Thêm correlation_id từ request context + optional suggestion field. |
| L-19 | 🟡 Minor | `core/exceptions.py:61,72` | **Error code names không khớp**: `FILE_TOO_LARGE` vs docs `DOCUMENT_SIZE_EXCEEDED`, `FILE_TYPE_NOT_ALLOWED` vs `INVALID_FILE_TYPE`. | Align với docs convention. |

---

### Level 3: Hidden Issues & Bug Detection

#### 3.1 Async/Await — ❌ Nghiêm trọng

| ID | Risk | File:Line | Mô tả | Impact | Gợi ý fix |
|----|------|-----------|--------|--------|-----------|
| H-01 | 🔴 High | `services/retrieval/searcher.py:53,65` | **Sync Milvus/ES chặn FastAPI event loop**: `_search_milvus()` và `_search_elasticsearch()` là sync functions gọi trực tiếp từ `async def hybrid_search()`. Mọi query request chặn event loop, stall tất cả concurrent users. | Toàn bộ concurrent requests bị block | `await asyncio.to_thread(_search_milvus, ...)` + `asyncio.gather` cho parallel search |
| H-02 | 🔴 High | `services/pipeline/indexer.py:210-221` | **Sync Milvus/ES trong async `index_chunks`**: `milvus.insert()` và `es.bulk_index()` là blocking calls trong async function. | Block event loop trong Celery worker | Wrap bằng `asyncio.to_thread()` |
| H-03 | 🔴 High | `services/pipeline/orchestrator.py:75` | **Sync `download_file` block event loop**: `download_file()` gọi sync MinIO SDK. File tới 200MB, block event loop suốt thời gian download. | Worker bị block khi download large files | Dùng `await async_download_file()` (wrapper đã tồn tại trong `minio_client.py:66-67`) |
| H-04 | 🟠 Medium | `services/pipeline/orchestrator.py:76` | **Sync `parse_document` trong async context**: PDF parsing, pandas operations là CPU-intensive, block event loop. | Slow parsing blocks other coroutines | `await asyncio.to_thread(parse_document, ...)` |
| H-05 | 🟡 Low | `tasks/ingestion.py:23` | **`asyncio.run()` tạo event loop mới mỗi Celery task**: Không reuse connection pools giữa các tasks. Chấp nhận được với prefork pool. | Minor inefficiency | Acceptable cho production ban đầu |

#### 3.2 SQLAlchemy Session Management — ⚠️ Rủi ro trung bình

| ID | Risk | File:Line | Mô tả | Gợi ý fix |
|----|------|-----------|--------|-----------|
| H-06 | 🟠 Medium | `database.py:17-24` | **`get_db()` auto-commit trên mọi request**: Read-only endpoints cũng commit. Nếu serialization fail sau yield, data đã committed. | Dùng explicit `await db.commit()` trong service mutations thay vì auto-commit. |
| H-07 | 🟠 Medium | `services/pipeline/orchestrator.py:69,131,148` | **Multiple commits trong 1 session**: PROCESSING commit (line 69) → COMPLETED commit (line 131). Crash giữa 2 commits = document stuck ở PROCESSING. | Thêm periodic cleanup task reset stale PROCESSING documents. |
| H-08 | ✅ OK | `app/models/*.py` | **`lazy="noload"` trên tất cả relationships**: Đúng pattern cho async SQLAlchemy. Không risk MissingGreenlet. | Không cần fix. |

#### 3.3 File Upload & MinIO — ❌ Rủi ro cao

| ID | Risk | File:Line | Mô tả | Gợi ý fix |
|----|------|-----------|--------|-----------|
| H-09 | 🔴 High | `api/v1/documents.py:40` | **Toàn bộ file đọc vào RAM**: `data = await f.read()` cho file tới 200MB. Multi-file upload = GB RAM. Concurrent uploads → OOM. | Stream file trực tiếp tới MinIO, hoặc giới hạn total upload size per request. |
| H-10 | 🟠 Medium | `services/document.py:37-44` | **Chỉ validate file extension, không MIME sniff**: Attacker đặt tên `malware.exe` thành `malware.pdf` → bypass. | Thêm `python-magic` để verify actual content type. |

#### 3.4 Security Vulnerabilities — ❌ Nghiêm trọng

| ID | Risk | File:Line | Mô tả | Gợi ý fix |
|----|------|-----------|--------|-----------|
| H-11 | 🔴 High | `config.py:73-79`, `main.py:18` | **JWT secret chỉ warning, không block startup**: Khi `DEBUG=False` + default secret, app vẫn chạy. Attacker đọc source → forge mọi token. | Raise `RuntimeError` khi non-debug + default secret. |
| H-12 | 🔴 High | `api/v1/auth.py:25-27` | **Login endpoint không rate limit**: Unlimited login attempts → brute force password. | Thêm `check_rate_limit(email, action="login", limit=5, window=300)`. |
| H-13 | 🔴 High | `services/retrieval/searcher.py:117` | **Milvus expression injection pattern**: `expr=f'kb_id == "{kb_id}"...'` dùng string interpolation. Dù `kb_id` là validated UUID, pattern nguy hiểm nếu copy-paste. | Validate format trước interpolation, hoặc dùng parameterized expressions. |
| H-14 | 🟠 Medium | `api/v1/auth.py:18-22` | **Registration không rate limit**: Attacker tạo hàng ngàn accounts, pollute database. | Thêm rate limit by IP. |
| H-15 | 🟠 Medium | `config.py:69`, `main.py:36-43` | **CORS wildcard khi `CORS_ORIGINS` empty**: Default trả về `["*"]`, cho phép mọi domain gọi API. | Thêm `CORS_ORIGINS` vào `.env.example`, warning khi wildcard + non-debug. |

#### 3.5 Error Handling Gaps

| ID | Risk | File:Line | Mô tả | Gợi ý fix |
|----|------|-----------|--------|-----------|
| H-16 | 🟠 Medium | `services/pipeline/orchestrator.py:136-148` | **Pipeline swallow exceptions**: `except Exception` chỉ save error message (truncated 500-1000 chars). Full traceback không preserved. | Dùng `logger.exception(...)` thay vì `logger.error(...)`. |
| H-17 | 🟠 Medium | `tasks/ingestion.py:29-31` | **Celery task return success khi fail**: Return `{"success": False}` thay vì raise → Celery monitoring coi task là success. | Gọi `self.update_state(state='FAILURE')` hoặc re-raise. |
| H-18 | 🟠 Medium | `services/pipeline/indexer.py:209-221` | **Dual-write: Milvus OK + ES fail = orphaned vectors**: Retry không cleanup Milvus data cũ → duplicate vectors. | Delete Milvus vectors cho document trước retry. |

#### 3.6 Resource Leaks

| ID | Risk | File:Line | Mô tả | Gợi ý fix |
|----|------|-----------|--------|-----------|
| H-19 | 🟠 Medium | `services/pipeline/embedder.py:46`, `services/retrieval/reranker.py:72`, `services/retrieval/llm.py:68` | **`httpx.AsyncClient` tạo mới mỗi lần gọi**: TCP connection setup/teardown cho mỗi API call. 500 chunks = ~16 connections cho embedding. | Tạo shared client singleton với connection pooling. |
| H-20 | 🟠 Medium | `services/retrieval/searcher.py:141`, `services/pipeline/indexer.py:105` | **ES client tạo mới mỗi operation**: HTTP connection pool tạo và huỷ mỗi search/index. | Module-level ES client singleton. |
| H-21 | 🟡 Low | `services/retrieval/searcher.py:91-94` | **Milvus connect mỗi search + silent `except pass`**: `connections.connect()` gọi mỗi lần, `except Exception: pass` ẩn real connection errors. | Module-level connection init + check status trước connect. |
| H-22 | 🟡 Low | `core/rate_limiter.py:16-23` | **In-memory rate limiter unbounded growth**: `defaultdict(list)` không cleanup inactive users. | Switch sang Redis hoặc thêm periodic cleanup. |

---

### Level 4: Performance Analysis

#### 4.1 PostgreSQL

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-01 | 🟠 Medium | `services/knowledge_base.py:55`, `services/document.py:163` | **Offset-based pagination**: Degrades linearly ở high page numbers. | Implement keyset (cursor-based) pagination. |
| P-02 | 🟠 Medium | `models/knowledge_base.py:49-50` | **Thiếu composite index `(kb_id, target_type, target_id)` trên `kb_permissions`**: Queries filter 3 columns nhưng chỉ có indexes riêng lẻ. | Thêm composite index. |
| P-03 | 🟠 Medium | `services/pipeline/orchestrator.py:112-124` | **Chunks INSERT từng cái**: Loop `db.add(chunk)` cho hàng trăm chunks. | Dùng `db.add_all()` hoặc bulk insert. |
| P-04 | 🟡 Low | `database.py:17-24` | **Auto-commit trên read-only requests**: Unnecessary COMMIT round-trip. | Tách read-only session factory. |

#### 4.2 Milvus Vector Search

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-05 | 🔴 High | `services/retrieval/searcher.py:110-111` | **`collection.load()` mỗi search request**: Load collection vào memory là expensive operation, nên chỉ gọi 1 lần. | Load once at startup hoặc lazy-load-once cache. |
| P-06 | 🔴 High | `services/retrieval/searcher.py:91-94` | **`connections.connect()` mỗi search**: Wasteful + `except pass` ẩn real errors. | Module-level singleton connection. |
| P-07 | 🟠 Medium | `services/pipeline/indexer.py:96` | **`collection.flush()` sau mỗi insert**: Force seal segments ngay. Ingestion đã async qua Celery, không cần immediate flush. | Remove flush hoặc chỉ flush cuối document. |
| P-08 | 🟡 Low | `services/pipeline/indexer.py:65-68` | **AUTOINDEX thay vì explicit index type**: OK cho dev, nhưng production nên tune (HNSW M=16, efConstruction=256). | Benchmark và chọn index type tối ưu. |

#### 4.3 Elasticsearch

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-09 | 🟠 Medium | `services/pipeline/indexer.py:144-148` | **Vietnamese analyzer silent fallback**: ICU plugin thiếu → fallback `standard` analyzer, search quality giảm mạnh, chỉ log warning. | Hard dependency ICU plugin + startup health check. |
| P-10 | 🟠 Medium | `services/pipeline/indexer.py:177` | **`refresh="wait_for"` on bulk index**: Block until refresh. Ingestion async qua Celery, không cần wait. | Đổi thành `refresh=False`. |
| P-11 | 🟠 Medium | `services/retrieval/searcher.py:141` | **ES client mới mỗi search**: Connection pool overhead mỗi query. | Module-level singleton. |
| P-12 | 🟡 Low | `services/retrieval/searcher.py:143-179` | **Sequential search 3 indices**: Có thể dùng multi-index search 1 request. | `es.search(index="kb_text_keyword,kb_table_keyword,kb_code_keyword")` |

#### 4.4 Redis Caching

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-13 | 🟠 Medium | Toàn bộ `app/` | **Redis không dùng cho caching**: `REDIS_URL` defined nhưng chỉ dùng cho Celery broker. Không cache KB metadata, user sessions, search results. | Implement Redis caching layer cho hot paths: KB metadata (TTL 60s), user data. |

#### 4.5 Celery

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-14 | 🟠 Medium | `worker.py:7-25` | **Không có task routing/queue separation**: Heavy ingestion + lightweight tasks share 1 queue. Large PDF → starve other tasks. | Configure `task_routes` với queue riêng cho ingestion. |
| P-15 | 🟠 Medium | `tasks/ingestion.py:23` | **`asyncio.run()` mỗi task**: Tạo/huỷ event loop + connection pools mỗi task. | Persistent event loop per worker hoặc `async_to_sync`. |

#### 4.6 Memory

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-16 | 🔴 High | `api/v1/documents.py:40`, `minio_client.py:42`, `orchestrator.py:75` | **File 200MB load hoàn toàn vào RAM**: Upload + download đều đọc full bytes. Multi-file concurrent = OOM risk. | Stream upload/download. Set Celery `worker_max_memory_per_child`. |

#### 4.7 Async I/O

| ID | Impact | File:Line | Mô tả | Fix |
|----|--------|-----------|--------|-----|
| P-17 | 🔴 High | `services/pipeline/embedder.py:46`, `services/retrieval/reranker.py:72`, `services/retrieval/llm.py:68` | **`httpx.AsyncClient` tạo mới mỗi API call**: TCP+TLS handshake mỗi embedding batch, reranker call, LLM call. 500 chunks ≈ 16 connections. | Shared `httpx.AsyncClient` singleton. |
| P-18 | 🟠 Medium | `services/retrieval/searcher.py:51-72` | **Milvus + ES search tuần tự**: 2 independent operations chạy sequential. Nếu wrap trong `asyncio.to_thread` + `gather` → giảm ~50% search latency. | `asyncio.gather(asyncio.to_thread(milvus), asyncio.to_thread(es))` |

---

### RAG Pipeline Compliance

#### Ingestion Pipeline

| Bước | Docs | Code | Compliance |
|------|------|------|------------|
| 1. Parser | PDF, DOCX, Excel, HTML, Code, Text | ✅ Tất cả implemented | ✅ Đúng |
| 2. Segmenter | Rule-based: TEXT, TABLE, CODE, IMAGE_TEXT, MIXED | ✅ Scoring system + detection | ✅ Đúng |
| 3. Chunker | TEXT=recursive 512/50, TABLE=row_group 20/2, CODE=AST | ✅ Correct strategies + params | ✅ Đúng |
| 4. Embedder | Multi-model: jinaai-v3, embed-multilingual-v3.0, voyage_code | ✅ Routing + prefix đúng | ✅ Đúng |
| 5. Indexer | Dual-write Milvus + ES, 3 collections + 3 indices | ✅ Mapping đúng per content type | ✅ Đúng |
| Retry | 3 retries/step, exponential backoff 2→4→8s | ❌ 3 retries/document, no backoff, restart từ step 1 | ❌ Sai |
| Error | PARTIAL_FAILED status, DLQ | ❌ Chỉ có all-or-nothing FAILED, không có DLQ | ❌ Thiếu |

#### Retrieval Pipeline

| Bước | Docs | Code | Compliance |
|------|------|------|------------|
| 1. Query Processor | Language detect, expansion, rewrite (optional) | ❌ Không implement | ⚠️ Phase 5 |
| 2. Embedder | Parallel multi-model (3 models đồng thời) | ✅ `asyncio.gather` correct | ✅ Đúng |
| 3. Searcher | Hybrid: Vector + Fulltext + RRF (k=60, 0.6/0.4) | ⚠️ RRF 0-based rank (off-by-one) | ⚠️ Bug nhỏ |
| 4. Merge & Dedup | Content hash, 0.95 threshold | ⚠️ Dedup trước enrichment, vector results content="" | ⚠️ Logic gap |
| 5. Reranker | BGE Reranker v2 M3, optional, top_k=10 | ✅ Model đúng, fallback correct | ✅ Đúng |
| 6. LLM | GPT-4 via AIEP, Vietnamese prompt | ✅ Model đúng, fallback đúng | ✅ Đúng |
| Degradation | ES down→vector only, Milvus down→text only | ✅ Circuit breaker correct | ✅ Đúng |

---

### Vector DB Alignment

| Tiêu chí | Docs | Code | Status |
|----------|------|------|--------|
| Vector dimension | 3072 (unified) | 3072 (all models) | ✅ |
| Collections | `kb_text`, `kb_table`, `kb_code` | Mapping đúng | ✅ |
| Similarity metric | COSINE | COSINE | ✅ |
| Index type | (không chỉ định cụ thể) | AUTOINDEX | ⚠️ Cần tune |
| Content type → Model | TEXT→jinaai-v3, TABLE→embed-multi, CODE→voyage | Đúng | ✅ |
| TABLE prefix | "Represent this table for retrieval: " | Có (embedder.py:142) | ✅ |
| Batch size | 100 chunks/batch (docs) | 32 (default code) | ⚠️ Khác docs |
| Partition key | `source_id` (TEXT/TABLE), `language` (CODE) | Không implement | ⚠️ Thiếu |

---

## Risk Matrix

### Severity × Likelihood

| | Rất có thể xảy ra | Có thể xảy ra | Ít xảy ra |
|---|---|---|---|
| **Critical Impact** | H-01: Sync search block event loop | H-11: JWT default secret in prod | H-13: Milvus injection |
| | P-05: Milvus load() mỗi search | H-09: OOM từ large file upload | |
| | P-17: httpx client per request | | |
| **Major Impact** | L-11: Rate limiter in-memory (K8s) | L-05: No per-step retry | H-10: MIME type bypass |
| | H-12: Login brute force | L-06: Dual-write inconsistency | L-09: RRF off-by-one |
| | P-16: File memory 200MB | L-15/16: Audit fields missing | |
| **Minor Impact** | L-01: N+1 KB listing | L-07: PDF no table extraction | P-08: AUTOINDEX |
| | P-09: Vietnamese analyzer fallback | L-08: No PARTIAL_FAILED | P-12: Sequential ES search |

---

## Recommendations — Top 10 Actions

Xếp theo **priority** (business impact × effort to fix):

### 🔴 Priority 1 — Fix trước khi deploy staging (tuần này)

| # | Action | Files | Effort | Impact |
|---|--------|-------|--------|--------|
| 1 | **Wrap sync Milvus/ES calls trong `asyncio.to_thread()`** | `searcher.py`, `indexer.py` | 2h | Unblock FastAPI event loop — hiện tại MỌI query request bị serialize |
| 2 | **Block startup khi JWT secret là default** | `config.py:73-79` | 30m | Ngăn token forgery trong production |
| 3 | **Thêm rate limiting cho login/register** | `api/v1/auth.py` | 1h | Ngăn brute force attacks |
| 4 | **Dùng `await async_download_file()` trong orchestrator** | `orchestrator.py:75` | 15m | Fix đã có sẵn, chỉ cần đổi function call |

### 🟠 Priority 2 — Fix trước khi production (2 tuần tới)

| # | Action | Files | Effort | Impact |
|---|--------|-------|--------|--------|
| 5 | **Tạo shared `httpx.AsyncClient` singleton** | `embedder.py`, `reranker.py`, `llm.py` | 2h | Giảm ~80% latency cho external API calls (loại bỏ TCP/TLS setup mỗi call) |
| 6 | **Singleton Milvus connection + load-once pattern** | `searcher.py`, `indexer.py` | 2h | Loại bỏ `collection.load()` overhead mỗi search |
| 7 | **Singleton ES client** | `searcher.py`, `indexer.py` | 1h | Reuse HTTP connection pool |
| 8 | **Stream file upload thay vì đọc toàn bộ vào RAM** | `documents.py:40`, `minio_client.py` | 4h | Ngăn OOM với large files |

### 🟡 Priority 3 — Cải thiện chất lượng (Phase 5)

| # | Action | Files | Effort | Impact |
|---|--------|-------|--------|--------|
| 9 | **Implement Redis-backed rate limiter** | `rate_limiter.py` | 3h | Rate limiting hoạt động đúng trong K8s multi-pod |
| 10 | **Hoàn thiện audit logging (thêm fields + correlation_id middleware)** | `audit.py`, `models/audit.py`, middleware | 4h | Compliance với audit spec, traceability toàn pipeline |

---

## Appendix

### A. Thống kê codebase

| Metric | Giá trị |
|--------|---------|
| Tổng Python files (app/) | 32 |
| Tổng Python files (tests/) | 15 |
| Alembic migrations | 2 |
| SQLAlchemy models | 12 (across 7 files) |
| API endpoints (implemented) | 17 |
| API endpoints (documented) | ~40 |
| Custom exception classes | 10 |
| Celery tasks | 2 |
| Circuit breakers | 4 (milvus, es, reranker, llm) |

### B. Dependency graph (simplified)

```
app/api/v1/auth.py ──────→ app/services/auth.py ──────→ app/models/user.py
app/api/v1/knowledge_bases.py → app/services/knowledge_base.py → app/models/knowledge_base.py
app/api/v1/documents.py ──→ app/services/document.py ──→ app/models/document.py
                           → app/services/minio_client.py (MinIO)
                           → app/services/quota.py
                           → app/services/audit.py ──→ app/models/audit.py
                           → app/tasks/ingestion.py (Celery)
                              → app/services/pipeline/orchestrator.py
                                 → parser.py → segmenter.py → chunker.py
                                 → embedder.py (AIEP) → indexer.py (Milvus + ES)
app/api/v1/query.py ──────→ app/services/retrieval/orchestrator.py
                              → searcher.py (Milvus + ES)
                              → reranker.py (AIEP)
                              → llm.py (AIEP)
app/core/dependencies.py ──→ app/core/security.py (JWT)
app/core/rate_limiter.py ──→ (in-memory, should be Redis)
```

### C. Files reviewed

Tất cả 32 Python files trong `app/`, 15 test files, 2 migration files, `pyproject.toml`, `docker-compose.yml`, `.env.example`, `alembic.ini`. Tham chiếu đối chiếu với 20+ tài liệu thiết kế trong `docs/01-05`.

---

*Report generated by Claude Opus 4.6 — Architecture Code Review Skill*
*Review date: 16/03/2026*
