# Language-Specific Review Guide — Python / FastAPI / RAG

[CẬP NHẬT: 15/03/2026]

Hướng dẫn review chuyên sâu cho tech stack RAG Service QuickWin:
Python 3.11+, FastAPI, SQLAlchemy 2.0 async, Milvus, Elasticsearch, MinIO, Redis, Celery.

---

## 1. Python — Patterns cần kiểm tra

### 1.1 Async/Await

**Kiểm tra event loop blocking**:
- Tất cả I/O operations trong `async def` phải là async (không sync blocking)
- CPU-heavy operations (PDF parsing, embedding generation) phải dùng `run_in_executor()` hoặc chạy trong Celery worker
- Không dùng `time.sleep()` trong async context — dùng `asyncio.sleep()`
- Không dùng `requests` library — dùng `httpx` async

```bash
# Tìm sync blocking trong async context
grep -rn "time\.sleep\|requests\.\(get\|post\|put\|delete\)" app/ --include="*.py" | head -20

# Tìm sync file I/O
grep -rn "[^a]open(" app/ --include="*.py" | grep -v "__pycache__\|#\|test" | head -10
```

**Kiểm tra missing await**:
- Gọi coroutine mà không `await` → trả về coroutine object, không execute
- Phổ biến khi refactor từ sync sang async

```bash
# Tìm coroutine calls có thể thiếu await
grep -rn "async def " app/ --include="*.py" | \
  awk -F'def ' '{print $2}' | awk -F'(' '{print $1}' | \
  while read func; do
    grep -rn "$func(" app/ --include="*.py" | grep -v "await\|async def\|#\|__pycache__" | head -5
  done
```

**Kiểm tra asyncio.gather cho independent operations**:
```bash
# Tìm consecutive awaits có thể parallelize
grep -rn -A1 "await " app/services/ --include="*.py" | \
  grep -B1 "^\s*.*await " | head -20
```

### 1.2 GIL (Global Interpreter Lock)

- CPU-bound tasks (text extraction, chunking, embedding) KHÔNG nên chạy trên event loop
- Dùng `loop.run_in_executor(None, sync_function)` cho CPU-bound tasks
- Hoặc delegate sang Celery workers (khuyến nghị cho ingestion pipeline)
- I/O-bound tasks dùng asyncio là OK

```bash
# Tìm CPU-heavy operations trong async functions
grep -rn -B10 "extract\|parse\|chunk\|embed\|encode\|transform" app/ --include="*.py" | \
  grep "async def" | head -10
```

### 1.3 Mutable Default Arguments

Classic Python bug — mutable defaults shared across all calls:

```bash
grep -rn "def.*=\[\]\|def.*={}\|def.*=set()" app/ --include="*.py" | head -20
```

### 1.4 Context Managers

- File operations PHẢI dùng `with` / `async with`
- Database sessions PHẢI dùng `async with` hoặc dependency injection
- HTTP clients PHẢI dùng `async with` cho session lifecycle

```bash
# Tìm file operations không dùng context manager
grep -rn "\.read()\|\.write()\|\.close()" app/ --include="*.py" | \
  grep -v "with\|#\|__pycache__" | head -10
```

### 1.5 Type Hints

- Tất cả public functions phải có type hints (params + return type)
- Dùng `Optional[T]` hoặc `T | None` cho nullable types
- Dùng `list[T]`, `dict[K, V]` (Python 3.9+ syntax) thay vì `List[T]`, `Dict[K, V]`
- Generic types phải constrained

```bash
# Tìm functions thiếu return type hint
grep -rn "def " app/ --include="*.py" | grep -v "->.*:" | \
  grep -v "__init__\|__str__\|__repr__\|#\|__pycache__" | head -20
```

### 1.6 Exception Handling

- KHÔNG dùng bare `except:` — luôn specify exception type
- KHÔNG swallow exceptions (except + pass)
- Dùng `except SomeError as e:` để có access vào error object
- Re-raise hoặc wrap exceptions khi cần

```bash
# Tìm bare except
grep -rn "except:" app/ --include="*.py" | grep -v "#\|__pycache__" | head -10

# Tìm swallowed exceptions
grep -rn -A1 "except" app/ --include="*.py" | grep -B1 "pass$" | head -10
```

---

## 2. FastAPI — Patterns cần kiểm tra

### 2.1 Route Patterns

- Route handlers phải là `async def`
- Dùng `APIRouter` với `prefix` và `tags`
- Khai báo `response_model` cho mỗi endpoint
- Dùng proper status codes: `status_code=201` cho POST create, `status_code=204` cho DELETE
- Path parameters dùng type hints: `kb_id: UUID`

```bash
# Liệt kê tất cả route definitions
grep -rn "@router\.\(get\|post\|put\|patch\|delete\)" app/api/ --include="*.py" | head -30

# Kiểm tra route handlers có response_model
grep -rn -A1 "@router\." app/api/ --include="*.py" | grep -v "response_model\|#\|--" | head -20
```

### 2.2 Dependency Injection

- Database session: `db: AsyncSession = Depends(get_db)`
- Current user: `current_user: User = Depends(get_current_user)`
- Service instances: inject qua `Depends()` hoặc function parameters
- KHÔNG tạo session/service thủ công trong handlers
- Dependencies phải stateless (không giữ state giữa requests)

```bash
# Kiểm tra dependency injection usage
grep -rn "Depends(" app/api/ --include="*.py" | head -20

# Kiểm tra handler parameters
grep -rn "async def " app/api/ --include="*.py" | head -20
```

### 2.3 Middleware

- CORS middleware configured đúng
- Exception handler middleware cho custom exceptions
- Request logging middleware (nếu có)
- Auth middleware hoặc dependency
- Rate limiting middleware (nếu có)

```bash
# Kiểm tra middleware configuration
grep -rn "add_middleware\|middleware\|CORSMiddleware" app/ --include="*.py" | head -10
```

### 2.4 Background Tasks

- Dùng FastAPI `BackgroundTasks` cho quick async operations
- Dùng Celery cho long-running tasks (ingestion pipeline)
- KHÔNG mix: heavy processing trong BackgroundTasks (nó vẫn chạy trên event loop)

```bash
# Kiểm tra BackgroundTasks usage
grep -rn "BackgroundTasks\|background_tasks\|add_task" app/ --include="*.py" | head -10
```

### 2.5 File Upload Handling

- Dùng `UploadFile` type (FastAPI streaming)
- Validate file size trước khi read
- Validate content_type
- Sanitize filename
- Stream to MinIO, không load toàn bộ vào memory

```bash
# Kiểm tra file upload handling
grep -rn "UploadFile\|upload_file\|file:" app/api/ --include="*.py" | head -10
```

---

## 3. SQLAlchemy 2.0 Async — Patterns cần kiểm tra

### 3.1 Async Session Management

- Dùng `async_sessionmaker` để tạo session factory
- Session inject qua FastAPI `Depends(get_db)`
- Session scope = 1 request (không share giữa requests)
- Luôn dùng `async with session:` hoặc dependency injection
- `commit()` cuối operation, `rollback()` khi error

```bash
# Kiểm tra session factory
grep -rn "async_sessionmaker\|create_async_engine\|AsyncSession" app/ --include="*.py" | head -10

# Kiểm tra get_db dependency
grep -rn -A15 "async def get_db" app/ --include="*.py" | head -20
```

### 3.2 Relationship Loading (tránh MissingGreenlet)

- KHÔNG dùng lazy loading trong async context
- Dùng `selectinload()` hoặc `joinedload()` trong queries
- Hoặc set `lazy="selectin"` trên relationship definition
- Dùng `expire_on_commit=False` nếu cần access attributes sau commit

```bash
# Kiểm tra relationship definitions
grep -rn "relationship(" app/models/ --include="*.py" | head -20

# Kiểm tra eager loading trong queries
grep -rn "selectinload\|joinedload\|subqueryload" app/ --include="*.py" | head -10
```

### 3.3 Query Patterns (SQLAlchemy 2.0 style)

- Dùng `select()` thay vì `query()` (deprecated)
- Dùng `session.execute(select(...))` pattern
- Dùng `session.scalars()` cho single-column results
- Filter dùng `where()` clause
- Pagination dùng `limit()` và `offset()`

```bash
# Kiểm tra query style
grep -rn "\.query(\|session\.query" app/ --include="*.py" | head -10
grep -rn "select(\|session\.execute\|session\.scalars" app/ --include="*.py" | head -20
```

### 3.4 Migration Patterns (Alembic)

- Mỗi schema change có migration file tương ứng
- Migration có cả `upgrade()` và `downgrade()`
- Migration chain không bị broken (linear revision history)
- Data migrations tách riêng khỏi schema migrations

```bash
# Kiểm tra Alembic migrations
find alembic/versions/ -name "*.py" -type f | sort | head -20

# Kiểm tra migration heads
grep -rn "revision\|down_revision" alembic/versions/ --include="*.py" | head -20
```

### 3.5 Query Optimization

- Không SELECT * — chỉ select columns cần thiết
- Eager load relationships cần thiết
- Batch operations cho bulk inserts
- Index hints cho complex queries

---

## 4. RAG Pipeline — Patterns cần kiểm tra

### 4.1 Chunking Strategy

- Chunk size phải consistent giữa config và implementation
- Chunk overlap phải hợp lý (10-20% chunk size)
- Metadata preservation: mỗi chunk giữ reference đến source document
- Chunking strategy match với `docs/03_Data_Integration/04_content_segmentation.md`

```bash
# Kiểm tra chunking configuration
grep -rn -i "chunk_size\|chunk_overlap\|max_chunk\|split" app/ --include="*.py" | head -20
```

### 4.2 Embedding Pipeline

- Embedding model phải CÙNG MODEL cho ingestion và retrieval
- Vector dimensions phải match giữa model output và Milvus schema
- Batch embedding cho efficiency (không embed từng chunk riêng lẻ)
- Model loading: load 1 lần, reuse (không load lại mỗi request)
- Normalization: L2 normalize nếu dùng cosine similarity

```bash
# Kiểm tra embedding configuration
grep -rn -i "embedding\|model_name\|encode\|vector_dim\|dimensions" app/ --include="*.py" | head -20
```

### 4.3 Hybrid Search

- Vector search (Milvus): semantic similarity
- Fulltext search (Elasticsearch): keyword matching
- Fusion strategy: Reciprocal Rank Fusion (RRF) hoặc weighted combination
- Score normalization trước khi combine
- Top-k parameter cho mỗi search type

### 4.4 Reranking

- Cross-encoder reranking cho top candidates (nếu implement)
- Reranking model phải phù hợp với domain
- Reranking chỉ áp dụng cho top-N results (không rerank toàn bộ)

---

## 5. Celery — Patterns cần kiểm tra

### 5.1 Task Patterns

- Task serialization: dùng JSON (KHÔNG pickle — security risk)
- Task naming: explicit name thay vì auto-generated
- Task idempotency: task chạy lại phải cho cùng kết quả
- Task signatures: typed parameters với defaults
- Task binding: `@task(bind=True)` để access `self`

```bash
# Kiểm tra Celery task definitions
grep -rn "@.*task\|@shared_task\|@celery_app\.task" . --include="*.py" | head -20

# Kiểm tra serialization config
grep -rn "task_serializer\|accept_content\|result_serializer" . --include="*.py" | head -10
```

### 5.2 Retry & Error Handling

- `max_retries` phải được set (không retry vô hạn)
- `retry_backoff=True` cho exponential backoff
- Specific exceptions cho retry: `autoretry_for=(ConnectionError, TimeoutError)`
- Dead letter queue cho permanently failed tasks

```bash
# Kiểm tra retry configuration
grep -rn "max_retries\|retry_backoff\|autoretry_for\|retry(" . --include="*.py" | head -10
```

### 5.3 Result Backend

- Result expiry configured (không lưu results vô hạn)
- Result backend phù hợp (Redis cho short-lived results)
- Task results không chứa large data (chỉ status + metadata)

### 5.4 Task Timeouts

- `soft_time_limit`: raise `SoftTimeLimitExceeded` để task cleanup
- `time_limit`: hard kill sau timeout
- Ingestion tasks: timeout phải đủ cho large documents

```bash
# Kiểm tra timeout configuration
grep -rn "time_limit\|soft_time_limit" . --include="*.py" | head -10
```

---

## 6. Infrastructure Clients — Patterns cần kiểm tra

### 6.1 MinIO Client

- Client initialization: endpoint, access_key, secret_key từ config
- Bucket creation: check exists trước khi create
- File upload: streaming (không load vào memory)
- File download: streaming response
- Error handling: network errors, bucket not found

```bash
# Kiểm tra MinIO client usage
grep -rn "Minio\|minio\|bucket\|put_object\|get_object" app/ --include="*.py" | head -20
```

### 6.2 Milvus Client (pymilvus)

- Connection management: connect/disconnect lifecycle
- Collection schema: field definitions match embedding model
- Index creation: type + parameters
- Search parameters: consistency level, timeout
- Batch operations: bulk insert cho embeddings

```bash
# Kiểm tra Milvus client usage
grep -rn "pymilvus\|MilvusClient\|Collection\|connections\.connect" app/ --include="*.py" | head -20
```

### 6.3 Elasticsearch Client

- Async client: `AsyncElasticsearch`
- Index mapping: field types match data
- Bulk indexing: dùng `helpers.async_bulk()` cho efficiency
- Search queries: proper query DSL
- Connection: authentication, SSL configuration

```bash
# Kiểm tra Elasticsearch client usage
grep -rn "elasticsearch\|AsyncElasticsearch\|es_client\|index\|search" app/ --include="*.py" | head -20
```

### 6.4 Redis Client

- Async client: `aioredis` hoặc `redis.asyncio`
- Connection pooling
- Key naming convention: `{prefix}:{entity}:{id}`
- TTL cho tất cả cache keys
- Serialization: JSON cho structured data

```bash
# Kiểm tra Redis client usage
grep -rn "redis\|aioredis\|Redis\|cache" app/ --include="*.py" | head -20
```
