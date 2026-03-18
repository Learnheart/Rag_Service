# Anti-Patterns Catalog — RAG Service QuickWin

[CẬP NHẬT: 15/03/2026]

Các anti-pattern cần tìm khi review codebase RAG Service QuickWin.
Mỗi pattern bao gồm: mô tả, cách nhận biết, ví dụ, và mức severity.
Tập trung vào Python, FastAPI, SQLAlchemy async, và RAG pipeline.

---

## Category A — Architecture Anti-Patterns

### A1. Layered Architecture Violation
**Severity**: Critical
**Mô tả**: Code vi phạm dependency direction của kiến trúc layered `api/v1/ → services/ → models/`.
**Nhận biết**:
- Router import trực tiếp từ `models/` (bypass `services/`)
- Model import từ `services/` hoặc `api/`
- Schema import từ `models/` (coupling data layer vào validation layer)
- Business logic nằm trong router handler thay vì service

```bash
# Tìm router import trực tiếp từ models
grep -rn "from app.models" app/api/ --include="*.py" | head -20

# Tìm model import từ services/api
grep -rn "from app.services\|from app.api" app/models/ --include="*.py" | head -20

# Tìm business logic trong router (dấu hiệu: query database trực tiếp)
grep -rn "session\.\|\.execute(\|\.commit()" app/api/ --include="*.py" | head -20
```

### A2. God Module
**Severity**: Major
**Mô tả**: Một file Python làm quá nhiều việc, vi phạm Single Responsibility.
**Nhận biết**:
- File > 500 dòng
- Class có > 20 methods
- Module có > 15 functions
- Tên chung chung: `utils.py`, `helpers.py`, `manager.py`

```bash
# Tìm God files trong app/
find app/ -name "*.py" -type f ! -path '*/__pycache__/*' | \
  while read f; do
    lines=$(wc -l < "$f" 2>/dev/null || echo 0)
    if [ "$lines" -gt 300 ]; then echo "  $f: $lines lines"; fi
  done | sort -t: -k2 -rn | head -20
```

### A3. Leaky Abstraction
**Severity**: Major
**Mô tả**: Implementation details của infrastructure leak lên business layer.
**Nhận biết**:
- Service methods trả về SQLAlchemy model objects ra ngoài (nên trả Pydantic schema)
- Router handler biết về database session internals
- Business logic chứa MinIO bucket names, Milvus collection names hardcode
- HTTP status codes trong service layer (nên chỉ ở router)

### A4. Missing Service Layer
**Severity**: Major
**Mô tả**: Router handler chứa business logic trực tiếp, không qua service.
**Nhận biết**:
- Route handler dài > 30 dòng
- Route handler gọi ORM trực tiếp
- Route handler chứa if/else business rules

### A5. Scattered Configuration
**Severity**: Minor
**Mô tả**: Config values nằm rải rác thay vì tập trung trong `config.py`.
**Nhận biết**:
- `os.getenv()` hoặc `os.environ` gọi trực tiếp ở nhiều files
- Magic numbers/strings hardcode (port, timeout, limit values)
- Duplicate config reads

```bash
# Tìm os.getenv/os.environ usage ngoài config.py
grep -rn "os\.getenv\|os\.environ" app/ --include="*.py" | \
  grep -v "config.py\|__pycache__" | head -20
```

---

## Category B — Python Anti-Patterns

### B1. Mutable Default Arguments
**Severity**: Critical
**Mô tả**: Dùng mutable objects (list, dict, set) làm default argument — Python classic bug.
**Nhận biết**:

```bash
# Tìm mutable default arguments
grep -rn "def.*=\[\]\|def.*={}\|def.*=set()" app/ --include="*.py" | head -20
```

**Ví dụ sai**:
```python
def process_chunks(chunks: list = []):  # Bug: shared across calls
    chunks.append(new_chunk)
```

**Cách sửa**:
```python
def process_chunks(chunks: list | None = None):
    if chunks is None:
        chunks = []
```

### B2. Bare Except
**Severity**: Major
**Mô tả**: `except:` hoặc `except Exception:` bắt tất cả exceptions, kể cả `KeyboardInterrupt`, `SystemExit`.
**Nhận biết**:

```bash
# Tìm bare except
grep -rn "except:" app/ --include="*.py" | grep -v "except:\s*#\|# noqa" | head -20

# Tìm except Exception mà chỉ pass
grep -rn -A1 "except Exception" app/ --include="*.py" | grep -B1 "pass\|continue" | head -20
```

### B3. GIL-Unaware CPU Operations
**Severity**: Major
**Mô tả**: CPU-bound tasks (embedding generation, PDF parsing) chạy trên event loop, block async operations.
**Nhận biết**:
- Heavy computation trong async function mà không dùng `run_in_executor`
- PDF parsing, text extraction trực tiếp trong async handler
- Embedding model inference trong async context

```bash
# Tìm CPU-heavy operations trong async functions
grep -rn -B10 "extract_text\|parse_pdf\|generate_embedding\|encode(" app/ --include="*.py" | \
  grep "async def" | head -20
```

### B4. Context Manager Misuse
**Severity**: Major
**Mô tả**: File handles, database sessions, connections không dùng context manager (`with`/`async with`).
**Nhận biết**:

```bash
# Tìm open() không có with
grep -rn "open(" app/ --include="*.py" | grep -v "with\|#\|__pycache__" | head -20

# Tìm file operations mà không có context manager
grep -rn "\.read()\|\.write()\|\.close()" app/ --include="*.py" | head -20
```

### B5. Late Binding Closures
**Severity**: Minor
**Mô tả**: Lambda hoặc closure trong loop bắt biến loop variable bằng reference, không bằng value.
**Nhận biết**:
- `lambda` trong `for` loop
- Callback functions tham chiếu biến loop

### B6. Silent Failure
**Severity**: Critical
**Mô tả**: Error bị nuốt (swallowed), hệ thống fail không ai biết.
**Nhận biết**:

```bash
# Tìm except chỉ có pass
grep -rn -A2 "except" app/ --include="*.py" | grep -B1 "pass$" | head -20

# Tìm except chỉ có print/logging mà không re-raise
grep -rn -A3 "except" app/ --include="*.py" | \
  grep -E "print\(|logger\.(info|debug)" | head -20
```

### B7. Missing Type Hints
**Severity**: Info
**Mô tả**: Functions thiếu type hints, giảm readability và IDE support.
**Nhận biết**:

```bash
# Tìm functions thiếu return type hint
grep -rn "def " app/ --include="*.py" | grep -v "->.*:" | \
  grep -v "__init__\|__str__\|__repr__" | head -20
```

---

## Category C — FastAPI Anti-Patterns

### C1. Sync in Async Context
**Severity**: Critical
**Mô tả**: Gọi synchronous blocking I/O bên trong `async def` handler, block event loop.
**Nhận biết**:
- `open()` thay vì `aiofiles.open()`
- `requests.get()` thay vì `httpx.AsyncClient`
- `time.sleep()` thay vì `asyncio.sleep()`
- Sync MinIO SDK calls trong async handler
- Sync file processing (PDF, DOCX) trong async handler

```bash
# Tìm sync I/O trong async functions
grep -rn "import requests\|from requests\|requests\.get\|requests\.post" \
  app/ --include="*.py" | head -10

grep -rn "time\.sleep" app/ --include="*.py" | head -10

# Tìm sync open() (nên dùng aiofiles)
grep -rn "[^a]open(" app/ --include="*.py" | grep -v "__pycache__\|#\|binary" | head -10
```

### C2. Missing Dependency Injection
**Severity**: Major
**Mô tả**: Service hoặc database session tạo thủ công trong route handler thay vì dùng `Depends()`.
**Nhận biết**:
- `AsyncSession()` tạo trực tiếp trong handler
- Service class instantiate trực tiếp
- `get_db()` gọi thủ công (không qua `Depends`)

```bash
# Tìm session tạo thủ công
grep -rn "AsyncSession(\|async_session()" app/api/ --include="*.py" | head -10

# Tìm handler thiếu Depends
grep -rn "async def " app/api/ --include="*.py" | grep -v "Depends\|dependencies" | head -20
```

### C3. Response Model Mismatch
**Severity**: Major
**Mô tả**: Endpoint trả về data không match với `response_model` khai báo.
**Nhận biết**:
- Route có `response_model` nhưng return dict hoặc ORM object không đúng schema
- Route không có `response_model` → response schema không documented trong OpenAPI
- Pydantic validation error khi response được serialize

### C4. Missing Error Handling Middleware
**Severity**: Major
**Mô tả**: Custom exceptions không có handler, trả raw 500 error.
**Nhận biết**:
- Custom exceptions defined nhưng không có `@app.exception_handler`
- Unhandled exceptions propagate ra client với stack trace

```bash
# Kiểm tra exception handlers
grep -rn "exception_handler\|add_exception_handler" app/ --include="*.py" | head -10

# So sánh với custom exceptions defined
grep -rn "class.*Exception\|class.*Error" app/core/exceptions.py | head -20
```

### C5. Missing Auth on Endpoints
**Severity**: Critical
**Mô tả**: Endpoint cần authentication nhưng không có `Depends(get_current_user)`.
**Nhận biết**:

```bash
# Liệt kê tất cả endpoints và check auth dependency
grep -rn "@router\." app/api/ --include="*.py" | head -30

# Tìm endpoints không có auth dependency
grep -rn -A5 "@router\.\(get\|post\|put\|patch\|delete\)" app/api/ --include="*.py" | \
  grep "async def" | head -20
```

---

## Category D — SQLAlchemy Async Anti-Patterns

### D1. N+1 Query Pattern
**Severity**: Major
**Mô tả**: Loop qua collection, mỗi iteration lazy load relationship → N+1 database queries.
**Nhận biết**:
- Loop qua `.all()` results rồi access relationship attribute
- Relationship không có `lazy="selectin"` hoặc explicit `selectinload()`

```bash
# Tìm relationship definitions thiếu loading strategy
grep -rn "relationship(" app/models/ --include="*.py" | grep -v "lazy=\|selectinload\|joinedload" | head -20

# Tìm potential N+1 trong services
grep -rn "for.*in.*result\|for.*in.*items\|for.*in.*\.all()" app/services/ --include="*.py" | head -20
```

### D2. Session Leak
**Severity**: Critical
**Mô tả**: Async session không được close/commit/rollback đúng cách.
**Nhận biết**:
- Session tạo mà không dùng `async with`
- Missing `await session.commit()` sau mutations
- Missing `await session.rollback()` trong except block
- Session truyền ra ngoài scope mà không close

```bash
# Kiểm tra session management
grep -rn "session\.\(commit\|rollback\|close\)" app/ --include="*.py" | head -20

# Kiểm tra get_db dependency pattern
grep -rn -A10 "async def get_db" app/ --include="*.py" | head -15
```

### D3. Lazy Loading in Async Context
**Severity**: Critical
**Mô tả**: SQLAlchemy lazy loading trong async context gây `MissingGreenlet` error.
**Nhận biết**:
- Relationship access mà không có eager loading trong async session
- `relationship()` không specify `lazy` parameter

```bash
# Tìm relationships mà có thể gây MissingGreenlet
grep -rn "relationship(" app/models/ --include="*.py" | head -20
```

### D4. Transaction Misuse
**Severity**: Major
**Mô tả**: Transaction boundaries không rõ ràng, commit quá sớm hoặc quá muộn.
**Nhận biết**:
- Multiple commits trong 1 business operation (nên chỉ 1 commit cuối)
- Commit trước khi tất cả related operations hoàn thành
- Thiếu rollback trong error path

### D5. Mixing Sync and Async Sessions
**Severity**: Critical
**Mô tả**: Dùng sync `Session` xen kẽ với `AsyncSession` — gây threading issues.
**Nhận biết**:

```bash
# Tìm sync Session usage
grep -rn "from sqlalchemy.orm import Session\|Session()" app/ --include="*.py" | \
  grep -v "AsyncSession\|async_session" | head -10
```

---

## Category E — RAG-Specific Anti-Patterns

### E1. Embedding Model Mismatch
**Severity**: Critical
**Mô tả**: Embedding model dùng cho ingestion khác với model dùng cho retrieval → search results sai.
**Nhận biết**:
- Hai nơi define embedding model name/config khác nhau
- Vector dimensions trong Milvus schema không match với model output
- Model version khác nhau giữa ingestion và query

```bash
# Tìm embedding model configuration
grep -rn -i "embedding\|model_name\|dimensions\|vector_dim" app/ --include="*.py" | head -20

# Tìm Milvus collection schema
grep -rn "FieldSchema\|CollectionSchema\|dim=" app/ --include="*.py" | head -20
```

### E2. Chunk Size Inconsistency
**Severity**: Major
**Mô tả**: Chunk size/overlap configuration không nhất quán giữa ingestion và retrieval.
**Nhận biết**:
- Chunk size hardcode ở nhiều nơi với giá trị khác nhau
- Chunk overlap ratio không hợp lý (quá lớn hoặc quá nhỏ)
- Chunking strategy không match với `docs/03_Data_Integration/04_content_segmentation.md`

```bash
# Tìm chunk size configuration
grep -rn -i "chunk_size\|chunk_overlap\|max_chunk\|split_size" app/ --include="*.py" | head -20
```

### E3. Vector Index Misconfiguration
**Severity**: Major
**Mô tả**: Milvus index type hoặc search parameters không phù hợp với use case.
**Nhận biết**:
- FLAT index cho collection lớn (nên dùng HNSW hoặc IVF)
- Search parameters (nprobe, ef) dùng default values
- Metric type (L2 vs IP vs COSINE) không match với embedding normalization

```bash
# Tìm Milvus index configuration
grep -rn -i "index_type\|IndexType\|metric_type\|nprobe\|ef=" app/ --include="*.py" | head -20
```

### E4. Missing Pipeline Error Recovery
**Severity**: Major
**Mô tả**: Ingestion pipeline fail ở giữa mà không có recovery mechanism.
**Nhận biết**:
- Document status stuck ở `processing` khi task fail
- Partial data (chunks trong DB nhưng không có vectors trong Milvus)
- Không có retry mechanism cho failed pipeline steps
- Không có cleanup cho partial results

### E5. Retrieval Without RBAC Filtering
**Severity**: Critical
**Mô tả**: Vector search trả về kết quả từ tất cả collections mà không filter theo user permissions.
**Nhận biết**:
- Search query không filter theo `user_id` hoặc `knowledge_base_id`
- User có thể search content từ KB của người khác

---

## Category F — Security Anti-Patterns

### F1. Hardcoded Secrets
**Severity**: Critical
**Nhận biết**:

```bash
# Tìm hardcoded secrets trong Python code
grep -rn -iE \
  "(password|secret|api.?key|access.?token|private.?key|auth.?token|jwt.?secret)\s*[:=]\s*['\"][^'\"]{6,}" \
  --include="*.py" --include="*.env" --include="*.yml" --include="*.yaml" --include="*.toml" \
  . 2>/dev/null | grep -v ".git\|__pycache__\|.venv\|test" | head -20
```

### F2. SQL Injection via Raw Queries
**Severity**: Critical
**Mô tả**: Dùng `text()` hoặc f-string để build SQL queries với user input.
**Nhận biết**:

```bash
# Tìm raw SQL queries
grep -rn "text(\|execute(\|\.raw(" app/ --include="*.py" | head -20

# Tìm f-string SQL
grep -rn "f\".*SELECT\|f\".*INSERT\|f\".*UPDATE\|f\".*DELETE" app/ --include="*.py" | head -10
```

### F3. Missing Auth Middleware
**Severity**: Critical
**Mô tả**: Protected endpoints không có authentication/authorization dependency.
**Nhận biết**:

```bash
# Liệt kê endpoints và kiểm tra auth
grep -rn -A10 "@router\.\(get\|post\|put\|patch\|delete\)" app/api/ --include="*.py" | \
  grep -E "async def|get_current_user|Depends" | head -30
```

### F4. Mass Assignment
**Severity**: Major
**Mô tả**: Spread toàn bộ request data vào ORM model mà không filter fields.
**Nhận biết**:

```bash
# Tìm potential mass assignment trong Python
grep -rn "\*\*.*\.dict()\|\*\*.*\.model_dump()" app/ --include="*.py" | head -10
```

### F5. Insecure File Upload
**Severity**: Major
**Mô tả**: File upload không validate type, size, hoặc filename.
**Nhận biết**:
- Không check `content_type` của uploaded file
- Không check file size trước khi lưu
- Filename từ user input dùng trực tiếp (path traversal risk)
- Không scan file content (chỉ check extension)

```bash
# Tìm file upload handling
grep -rn "UploadFile\|upload\|file.*:" app/api/ --include="*.py" | head -20
```

---

## Category G — Performance Anti-Patterns

### G1. Sequential Awaits cho Independent Operations
**Severity**: Major
**Mô tả**: Await từng operation tuần tự khi chúng independent — nên dùng `asyncio.gather()`.
**Nhận biết**:

```bash
# Tìm sequential awaits
grep -rn -A1 "await " app/services/ --include="*.py" | grep -B1 "await " | head -20
```

**Ví dụ sai**:
```python
milvus_result = await search_milvus(query)
es_result = await search_elasticsearch(query)  # Có thể chạy song song!
```

**Cách sửa**:
```python
milvus_result, es_result = await asyncio.gather(
    search_milvus(query),
    search_elasticsearch(query)
)
```

### G2. Loading Entire File into Memory
**Severity**: Major
**Mô tả**: Đọc toàn bộ large file vào memory thay vì stream/chunk processing.
**Nhận biết**:
- `file.read()` cho uploaded files lớn
- Không dùng streaming upload/download cho MinIO
- PDF parsing load toàn bộ file vào RAM

### G3. Unbounded Cache
**Severity**: Major
**Mô tả**: In-memory cache hoặc Redis cache không có TTL hoặc max size.
**Nhận biết**:
- Global dicts dùng làm cache mà không có eviction
- Redis SET không có EXPIRE
- `@lru_cache` không có `maxsize`

```bash
# Tìm cache patterns
grep -rn "lru_cache\|cache\|dict()\s*#.*cache\|redis.*set(" app/ --include="*.py" | head -20
```

### G4. Missing Database Indexes
**Severity**: Major
**Mô tả**: Columns thường xuyên query/filter nhưng thiếu database index.
**Nhận biết**:
- `user_id` foreign keys không có index (thường đã auto-indexed)
- `status` fields dùng trong WHERE clause không có index
- `created_at` dùng cho ORDER BY không có index
- Composite queries thiếu compound index

```bash
# Kiểm tra index definitions
grep -rn "Index(\|index=True\|__table_args__" app/models/ --include="*.py" | head -20
```

---

## Category H — Maintainability Anti-Patterns

### H1. Dead Code
**Severity**: Info
**Nhận biết**:
- Functions/classes defined nhưng không được import/gọi
- Commented-out code blocks > 5 dòng
- Unreachable code sau `return`/`raise`

```bash
# Tìm commented-out code blocks
grep -rn "^\s*#.*def \|^\s*#.*class \|^\s*#.*import " app/ --include="*.py" | head -20
```

### H2. Inconsistent Naming
**Severity**: Info
**Nhận biết**:
- Mix snake_case và camelCase trong cùng layer
- Model names không match schema names
- Service method names không consistent

### H3. Missing Tests cho Critical Paths
**Severity**: Major
**Nhận biết**:
- Authentication/Authorization logic không có tests
- Document upload pipeline không có tests
- Search/Retrieval pipeline không có tests
- Quota enforcement logic không có tests

```bash
# So sánh source vs test files
echo "=== Source files ==="
find app/ -name "*.py" -type f ! -path '*/__pycache__/*' | wc -l
echo "=== Test files ==="
find tests/ -name "*.py" -type f ! -path '*/__pycache__/*' 2>/dev/null | wc -l
```

### H4. Duplicate Logic
**Severity**: Minor
**Mô tả**: Cùng một logic lặp lại ở nhiều nơi (RBAC check, quota check, audit log).
**Nhận biết**:
- Permission check code copy-paste trong nhiều services
- Audit logging code lặp lại
- Error handling patterns duplicate
