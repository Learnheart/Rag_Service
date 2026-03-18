---
name: integration-test-runner
description: >
  Tự động phân tích codebase RAG Service QuickWin, viết integration tests và chạy chúng, tạo report kết quả chi tiết.
  Sử dụng skill này bất cứ khi nào user yêu cầu: viết integration test, chạy integration test,
  kiểm tra các điểm tích hợp giữa các modules/services, test API endpoints, test database operations,
  test file upload/download (MinIO), test Redis cache/queue, test Celery tasks,
  hoặc bất kỳ dạng test nào liên quan đến sự tương tác giữa các thành phần hệ thống.
  Cũng trigger khi user nói "test integration", "chạy test", "viết test cho hệ thống",
  "kiểm tra API", "test database", "test end-to-end", "e2e test", "test toàn bộ hệ thống",
  "smoke test", hoặc đề cập đến việc kiểm tra sự kết nối giữa các thành phần. Skill này bao gồm
  cả việc detect test framework hiện tại, viết test mới, chạy test, và báo cáo kết quả.
  Tech stack: FastAPI, PostgreSQL, Milvus, Elasticsearch, MinIO, Redis, Celery, pytest, httpx.
---

# Integration Test Runner — RAG Service QuickWin

Skill giúp Claude Code tự động phân tích codebase RAG Service, viết integration tests cho toàn bộ các điểm
tích hợp, chạy chúng, và tạo report chi tiết.

## Tech Stack tham chiếu

| Thành phần | Công nghệ |
|-----------|------------|
| API Framework | FastAPI (Python 3.12+) |
| Database | PostgreSQL 15+ (SQLAlchemy async + asyncpg) |
| Migrations | Alembic |
| Vector DB | Milvus 2.3+ |
| Fulltext Search | Elasticsearch 8.x |
| File Storage | MinIO |
| Message Queue | Redis 7+ |
| Task Workers | Celery |
| Test Framework | pytest + pytest-asyncio |
| HTTP Test Client | httpx (AsyncClient + ASGITransport) |
| Container | Docker Compose |

## Cấu trúc project

```
app/
├── api/v1/           # API endpoints (auth, knowledge_bases, documents, health)
├── models/           # SQLAlchemy ORM models (user, knowledge_base, document, chunk, pipeline, audit)
├── services/         # Business logic (auth, knowledge_base, document, audit, quota, minio_client)
├── schemas/          # Pydantic schemas
├── core/             # Core utilities
├── config.py         # Settings (pydantic-settings)
├── database.py       # Async SQLAlchemy engine + session
└── main.py           # FastAPI app instance
tests/
├── conftest.py       # Global fixtures (async client)
├── __init__.py
└── integration/      # Integration tests (tạo mới)
```

## Workflow tổng quan

```
Phase 0: Detect     → Kiểm tra pytest, httpx, docker-compose, PostgreSQL/Redis/MinIO
Phase 1: Analyze    → Tìm integration points: DB, API, MinIO, Redis, Celery, AIEP
Phase 2: Plan       → Lên test plan: Auth, KB CRUD, Document, Quota, Audit, Pipeline
Phase 3: Write      → Viết tests bằng pytest + httpx AsyncClient + ASGITransport
Phase 4: Execute    → Chạy với pytest, quản lý containers PostgreSQL/Redis/MinIO
Phase 5: Report     → Tạo báo cáo kết quả
```

## Quy tắc vàng

- **Không bao giờ chạy test trên production database hoặc production services.**
  Luôn xác nhận với user rằng đang dùng test/staging environment.
- **Không xoá data thật.** Tests phải tự tạo test data và cleanup sau khi chạy xong.
- **Hỏi trước khi install dependencies.** Nếu cần cài thêm packages, liệt kê và xin phép.
- **Giữ nguyên tests hiện có.** Không sửa hoặc xoá tests đã có trừ khi user yêu cầu.

---

## Phase 0 — Detect Test Environment (Bắt buộc làm đầu tiên)

### 0.1 Phát hiện test framework và dependencies

Chạy script detect hoặc scan thủ công:

```bash
# Chạy script detect
bash .claude/skills/integration-test-runner/scripts/detect-test-env.sh .

# Hoặc scan thủ công
# Kiểm tra pytest và các dependencies trong pyproject.toml
cat pyproject.toml | grep -iE "(pytest|httpx|testcontainers|asyncio|faker|respx|factory)"

# Kiểm tra conftest.py hiện có
cat tests/conftest.py 2>/dev/null

# Kiểm tra existing test files
find tests/ -name "test_*.py" -o -name "*_test.py" 2>/dev/null
```

### 0.2 Phát hiện infrastructure hiện tại

Xác định hệ thống đang kết nối với những gì:

```bash
# Docker Compose — kiểm tra services
cat docker-compose.yml | grep -E "image:|container_name:|ports:"

# Database connection
grep -rn "DATABASE_URL" --include="*.py" --include="*.env*" --include="*.toml" . 2>/dev/null | head -10

# MinIO connection
grep -rn "MINIO" --include="*.py" --include="*.env*" . 2>/dev/null | head -10

# Redis connection
grep -rn "REDIS" --include="*.py" --include="*.env*" . 2>/dev/null | head -10

# External API calls (AIEP hoặc third-party)
grep -rn -iE "(httpx\.|requests\.|aiohttp)" --include="*.py" app/ 2>/dev/null | head -20
```

### 0.3 Kiểm tra test config hiện có

```bash
# Tìm test config
cat pyproject.toml | grep -A 10 "\[tool.pytest"

# Tìm conftest.py files
find . -name "conftest.py" ! -path "*/.git/*" 2>/dev/null

# Tìm .env.test
ls -la .env.test .env.testing 2>/dev/null

# Tìm existing tests
find tests/ -name "test_*.py" ! -path "*/.git/*" 2>/dev/null | head -20
```

### 0.4 Tổng hợp Discovery

Sau khi scan xong, tổng hợp thành bảng:

| Aspect | Giá trị mong đợi |
|--------|-----------------|
| **Language/Runtime** | Python 3.12+ |
| **Test Framework** | pytest + pytest-asyncio |
| **Test Runner** | `pytest tests/ -v` |
| **HTTP Test Client** | httpx AsyncClient + ASGITransport |
| **Database** | PostgreSQL 15+ (asyncpg + SQLAlchemy async) |
| **File Storage** | MinIO |
| **Cache/Queue** | Redis 7+ |
| **Task Worker** | Celery |
| **Container Support** | Docker Compose |
| **Existing Tests** | tests/conftest.py (minimal client fixture) |
| **Test Env Config** | .env.test (cần tạo nếu chưa có) |

Nếu **thiếu dependencies**:
- Đề xuất cài thêm: `respx`, `faker`, `factory-boy`, `testcontainers`
- Hỏi user có muốn thêm vào `pyproject.toml [project.optional-dependencies] dev` không

Nếu **không có test environment** (DB, services):
- Kiểm tra Docker: `docker --version && docker compose version`
- Nếu có Docker → dùng docker-compose.yml hiện có hoặc tạo docker-compose.test.yml riêng
- **Luôn hỏi user trước khi tạo/start infrastructure**

---

## Phase 1 — Analyze Integration Points

Mục tiêu: Tìm TẤT CẢ điểm mà code tương tác với hệ thống khác.

### 1.1 Database Integration Points (PostgreSQL + SQLAlchemy)

```bash
# SQLAlchemy models
find app/models/ -name "*.py" ! -name "__init__*" ! -name "__pycache__" | head -20

# Database session usage
grep -rn "AsyncSession\|get_db\|session\.\(add\|delete\|execute\|commit\|flush\)" \
  --include="*.py" app/ 2>/dev/null | head -30

# Alembic migrations
find alembic/versions/ -name "*.py" 2>/dev/null | head -10

# Raw SQL queries
grep -rn "\.execute\(.*text\|\.execute\(.*select\|\.execute\(.*insert" \
  --include="*.py" app/ 2>/dev/null | head -20
```

### 1.2 API Integration Points (FastAPI endpoints)

```bash
# Router definitions
grep -rn "@router\.\(get\|post\|put\|patch\|delete\)" \
  --include="*.py" app/api/ 2>/dev/null | head -30

# Dependency injection
grep -rn "Depends\(" --include="*.py" app/api/ 2>/dev/null | head -20
```

### 1.3 MinIO Integration (File Storage)

```bash
# MinIO client operations
grep -rn "minio\|put_object\|get_object\|remove_object\|make_bucket\|fput_object" \
  --include="*.py" app/ 2>/dev/null | head -20
```

### 1.4 Redis Integration (Cache/Queue)

```bash
# Redis operations
grep -rn "redis\|\.set\(.*\|\.get\(.*\|\.publish\|\.subscribe\|\.hset\|\.hget" \
  --include="*.py" app/ 2>/dev/null | head -20
```

### 1.5 Celery Task Integration

```bash
# Celery tasks
grep -rn "@celery_app\.task\|\.delay\(\|\.apply_async\(" \
  --include="*.py" app/ 2>/dev/null | head -20
```

### 1.6 Authentication/Authorization

```bash
# JWT và auth flows
grep -rn "jwt\|bearer\|get_current_user\|create.*token\|verify.*token\|hash.*password\|bcrypt" \
  --include="*.py" app/ 2>/dev/null | head -20
```

### 1.7 External API Calls (AIEP, Embedding, etc.)

```bash
# Outbound HTTP calls
grep -rn "httpx\.\(AsyncClient\|Client\)\|\.post\(.*http\|\.get\(.*http" \
  --include="*.py" app/ 2>/dev/null | grep -v test | head -20
```

**Output Phase 1**: Bảng tổng hợp tất cả integration points:

| # | Loại | Vị trí (file:line) | Đích | Hướng | Có test? |
|---|------|--------------------|------|-------|----------|
| 1 | Database | app/services/auth.py | PostgreSQL users table | Read/Write | ? |
| 2 | API | app/api/v1/auth.py | POST /api/v1/auth/register | Inbound | ? |
| 3 | MinIO | app/services/minio_client.py | MinIO file storage | Outbound | ? |
| 4 | Redis | app/services/quota.py | Redis rate limiting | Read/Write | ? |
| ... | ... | ... | ... | ... | ... |

---

## Phase 2 — Test Plan

Dựa trên Phase 1, tạo test plan xếp theo priority.

### 2.1 Priority Rules cho RAG Service

| Priority | Criteria | Ví dụ cụ thể |
|----------|----------|-------------|
| **P0 — Critical** | Auth flow, data mutation | Register, Login, Refresh token, tạo KB |
| **P1 — High** | Core business flows end-to-end | Tạo KB → Upload doc → Xem docs → Xoá doc |
| **P2 — Medium** | CRUD operations, quota | KB CRUD, Document list, quota enforcement |
| **P3 — Low** | Edge cases, audit, cleanup | Audit logging, trash/restore, pagination |

### 2.2 Test Groups cho RAG Service

```markdown
## Integration Test Plan — RAG Service QuickWin

### Scope
- Total integration points found: {N}
- Points with existing tests: {M}
- Points to write new tests: {N-M}

### Test Groups

#### Group 1: Authentication (P0)
- [ ] POST /api/v1/auth/register → 201 + user created in DB
- [ ] POST /api/v1/auth/register → 409 duplicate email
- [ ] POST /api/v1/auth/login → 200 + access_token + refresh_token
- [ ] POST /api/v1/auth/login → 401 wrong password
- [ ] POST /api/v1/auth/refresh → 200 + new access_token
- [ ] GET /api/v1/auth/me → 200 + user info (with valid token)
- [ ] GET /api/v1/auth/me → 401 (without token)

#### Group 2: Knowledge Base CRUD (P1)
- [ ] POST /api/v1/knowledge-bases → 201 + KB created
- [ ] GET /api/v1/knowledge-bases → 200 + list user's KBs
- [ ] GET /api/v1/knowledge-bases/{kb_id} → 200 + KB detail
- [ ] PUT /api/v1/knowledge-bases/{kb_id} → 200 + updated
- [ ] DELETE /api/v1/knowledge-bases/{kb_id} → soft delete
- [ ] Access control: user A cannot access user B's KB → 403/404

#### Group 3: Document Management (P1)
- [ ] POST /api/v1/knowledge-bases/{kb_id}/documents/upload → 201 + file stored
- [ ] GET /api/v1/knowledge-bases/{kb_id}/documents → 200 + list docs
- [ ] GET /api/v1/documents/{doc_id} → 200 + doc detail
- [ ] DELETE /api/v1/documents/{doc_id} → soft delete
- [ ] GET /api/v1/knowledge-bases/{kb_id}/trash → 200 + deleted docs
- [ ] POST /api/v1/knowledge-bases/{kb_id}/trash/restore → restore docs

#### Group 4: Quota Enforcement (P2)
- [ ] Tạo KB vượt MAX_KB_PER_USER → 403/429
- [ ] Upload file vượt MAX_DOC_SIZE_MB → 413
- [ ] Upload docs vượt MAX_DOCS_PER_KB → 403/429

#### Group 5: Audit Logging (P3)
- [ ] Mỗi action tạo audit log entry
- [ ] Audit log chứa đủ thông tin (user_id, action, resource, timestamp)

#### Group 6: E2E Flow (P1)
- [ ] Register → Login → Create KB → Upload Doc → List Docs → Delete Doc → Trash → Restore

### Infrastructure cần thiết
- [ ] Test database: PostgreSQL (docker-compose, port 5433 hoặc dùng DB riêng)
- [ ] Test Redis: Redis (docker-compose, port 6380 hoặc dùng instance riêng)
- [ ] Test MinIO: MinIO (docker-compose, port 9002 hoặc mock)
- [ ] .env.test với config test riêng
```

**Luôn hỏi user**: "Test plan này có hợp lý không? Có muốn thêm/bớt gì không?" trước khi sang Phase 3.

---

## Phase 3 — Write Integration Tests

Đọc file `references/test-strategies.md` cho patterns chi tiết.
Đọc file `references/framework-configs.md` cho setup guide pytest + httpx.
Đọc file `templates/test-helpers.md` cho helper functions.

### 3.1 Quy tắc chung khi viết tests

**Cấu trúc mỗi test file:**
```
1. Setup (fixtures)
   - Async DB session (transaction-based cleanup)
   - httpx AsyncClient qua ASGITransport
   - Test data factories
   - Auth token fixtures

2. Test cases
   - Arrange: Tạo test data qua factory/fixture
   - Act: Gọi API qua AsyncClient
   - Assert: Kiểm tra response + DB state + side effects

3. Cleanup (automatic via fixtures)
   - Transaction rollback hoặc TRUNCATE
   - Close sessions
```

**Naming convention:**
```
test_{module}_{integration_type}.py
  Ví dụ:
  test_auth_api.py
  test_knowledge_base_api.py
  test_document_upload.py
  test_quota_enforcement.py
  test_audit_logging.py
  test_e2e_flow.py
```

**Cấu trúc thư mục tests:**
```
tests/
├── conftest.py                    # Global fixtures: async engine, session, client, auth
├── __init__.py
└── integration/
    ├── __init__.py
    ├── conftest.py                # Integration-specific fixtures
    ├── test_auth_api.py           # Auth endpoints
    ├── test_knowledge_base_api.py # KB CRUD
    ├── test_document_api.py       # Document upload/delete/restore
    ├── test_quota_enforcement.py  # Quota limits
    ├── test_audit_logging.py      # Audit log entries
    └── test_e2e_flow.py           # End-to-end user journey
```

### 3.2 Patterns bắt buộc

**1. Test isolation** — Mỗi test PHẢI independent:
```
- Dùng transaction rollback: mỗi test chạy trong 1 transaction, rollback sau khi xong
- Hoặc TRUNCATE tables giữa các tests
- Không share state giữa tests
- Dùng faker/uuid cho test data
```

**2. Async test pattern** — Tất cả tests đều async:
```python
import pytest

@pytest.mark.asyncio
async def test_something(client, db_session):
    # Arrange
    ...
    # Act
    response = await client.post("/api/v1/...", json={...})
    # Assert
    assert response.status_code == 201
```

**3. httpx AsyncClient pattern:**
```python
from httpx import AsyncClient, ASGITransport
from app.main import app

@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
```

**4. Auth fixture pattern:**
```python
@pytest.fixture
async def auth_headers(client):
    # Register
    await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "TestPass123!"
    })
    # Login
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@example.com",
        "password": "TestPass123!"
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

**5. Database fixture pattern:**
```python
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

@pytest.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL)
    yield engine
    await engine.dispose()

@pytest.fixture
async def db_session(test_engine):
    async_session = async_sessionmaker(test_engine, expire_on_commit=False)
    async with async_session() as session:
        async with session.begin():
            yield session
            await session.rollback()
```

### 3.3 Viết test theo từng group trong test plan

Với mỗi group, tuân theo thứ tự:
1. Viết fixtures/helpers cần thiết
2. Viết happy path tests trước
3. Viết error/validation tests sau
4. Viết access control tests

### 3.4 Xử lý External Dependencies

Với MinIO:
- Dùng MinIO container thật qua Docker Compose (ưu tiên)
- Hoặc mock MinIO client bằng `unittest.mock.AsyncMock`
- Test cả upload và download flows

Với Redis:
- Dùng Redis container thật qua Docker Compose
- Test rate limiting, cache operations

Với External APIs (AIEP, embedding services):
- **KHÔNG gọi thật** — dùng `respx` để mock httpx calls
- Mock cả success và failure scenarios
- Verify request shape (URL, headers, body)

Với Celery tasks:
- Test task logic trực tiếp (không qua broker)
- Hoặc dùng `celery.contrib.testing` fixtures

---

## Phase 4 — Execute Tests

### 4.1 Pre-flight checks

Trước khi chạy, kiểm tra:

```bash
# Check Python version
python --version  # Cần >= 3.12

# Check pytest installed
python -m pytest --version

# Check Docker running (nếu cần containers)
docker info >/dev/null 2>&1 && echo "Docker running" || echo "Docker not running"

# Check test env file
test -f .env.test && echo ".env.test found" || echo "No .env.test"

# Check test database accessible
# pg_isready -h localhost -p 5433 -U test_user 2>/dev/null
```

### 4.2 Start test infrastructure (nếu cần)

```bash
# Option A: Dùng docker-compose.yml hiện có (dev environment)
docker compose up -d postgres redis minio
# Chờ services ready
docker compose ps

# Option B: Docker Compose riêng cho test (port khác)
docker compose -f docker-compose.test.yml up -d
sleep 5

# Option C: Inline containers
docker run -d --name test-postgres -p 5433:5432 \
  -e POSTGRES_DB=rag_test -e POSTGRES_USER=test -e POSTGRES_PASSWORD=test \
  postgres:15-alpine

docker run -d --name test-redis -p 6380:6379 redis:7-alpine

docker run -d --name test-minio -p 9002:9000 \
  -e MINIO_ROOT_USER=minioadmin -e MINIO_ROOT_PASSWORD=minioadmin \
  minio/minio:latest server /data
```

**Luôn confirm với user trước khi start containers.**

### 4.3 Run tests

```bash
# Chạy tất cả integration tests
pytest tests/integration/ -v --tb=long -x

# Chạy theo group
pytest tests/integration/test_auth_api.py -v --tb=long
pytest tests/integration/test_knowledge_base_api.py -v --tb=long
pytest tests/integration/test_document_api.py -v --tb=long

# Chạy với coverage
pytest tests/integration/ -v --tb=long --cov=app --cov-report=term-missing

# Chạy test cụ thể
pytest tests/integration/test_auth_api.py::test_register_success -v

# Chạy với output chi tiết
pytest tests/integration/ -v --tb=long -s --log-cli-level=DEBUG
```

### 4.4 Handle failures

Khi test fail:

1. **Đọc error output** — Phân loại lỗi:
   - **Infrastructure error**: asyncpg connection refused, MinIO unreachable → Fix infra, retry
   - **Migration error**: relation does not exist → Chạy `alembic upgrade head`
   - **Session error**: SQLAlchemy session closed/detached → Fix fixture lifecycle
   - **Assertion error**: Expected vs Actual mismatch → Review logic
   - **Timeout**: Test quá chậm → Tăng timeout hoặc optimize

2. **Tự động retry** cho infrastructure errors (tối đa 2 lần):
```bash
MAX_RETRIES=2
for i in $(seq 1 $MAX_RETRIES); do
  echo "Attempt $i/$MAX_RETRIES"
  pytest tests/integration/ -v --tb=long -x && break
  echo "Attempt $i failed, retrying in 5s..."
  sleep 5
done
```

3. **Nếu vẫn fail** — báo cáo chi tiết cho user:
   - File nào fail, test case nào
   - Error message đầy đủ
   - Stack trace
   - Gợi ý nguyên nhân và cách fix (xem `references/troubleshooting.md`)

### 4.5 Cleanup

```bash
# Stop test containers (nếu dùng riêng)
docker rm -f test-postgres test-redis test-minio 2>/dev/null || true

# Hoặc docker-compose
docker compose -f docker-compose.test.yml down -v 2>/dev/null

# Clean up temp files
rm -rf /tmp/test-uploads-* 2>/dev/null || true
```

---

## Phase 5 — Test Report

Đọc file `references/report-template.md` để lấy template cho report.

Sau khi chạy xong, tạo report tại `INTEGRATION_TEST_REPORT.md`.

### Report phải bao gồm:

```
# Integration Test Report — RAG Service QuickWin
## Summary (pass/fail/skip counts, runtime)
## Environment (Python version, pytest, infrastructure)
## Results by Group
  ### Auth Tests (X/Y passed)
  ### Knowledge Base Tests (X/Y passed)
  ### Document Management Tests (X/Y passed)
  ### Quota Enforcement Tests (X/Y passed)
  ### Audit Logging Tests (X/Y passed)
  ### E2E Flow Tests (X/Y passed)
## Failed Tests Detail (error, root cause, recommendation)
## Coverage Gaps (integration points chưa có test)
## Flaky Tests (tests không stable)
## Recommendations (actions để improve test suite)
```

---

## Chế độ hoạt động

Skill hỗ trợ 4 chế độ. Hỏi user hoặc tự suy luận từ context:

### Mode 1: Full Pipeline (default)
Chạy đầy đủ Phase 0 → 5. Dùng khi user nói chung chung như
"viết và chạy integration test cho hệ thống".

### Mode 2: Write Only
Chỉ Phase 0 → 3. Viết tests nhưng không chạy.
Dùng khi user nói "viết integration test" (không nhắc đến chạy).

### Mode 3: Run Only
Chỉ Phase 0, 4, 5. Chạy tests đã có và report.
Dùng khi user nói "chạy integration test" và đã có tests sẵn.

### Mode 4: Gap Analysis
Chỉ Phase 0, 1. Phân tích xem integration test coverage hiện tại thiếu gì.
Dùng khi user hỏi "integration test coverage đang thế nào".

---

## Xử lý edge cases

### Khi chưa có .env.test
- Tạo từ `.env.example` với config test riêng (DB port 5433, Redis port 6380, MinIO port 9002)
- Hoặc dùng environment variables inline khi chạy pytest

### Khi chưa chạy migrations trên test DB
- Chạy `alembic upgrade head` trước khi test
- Hoặc dùng `Base.metadata.create_all()` trong fixture (nhanh hơn, không cần Alembic)

### Khi không có Docker
- Database: dùng SQLite in-memory (giới hạn: không test PostgreSQL-specific features)
- MinIO: mock hoàn toàn bằng `unittest.mock`
- Redis: skip redis tests hoặc dùng `fakeredis`
- Ghi rõ limitations trong report

### Khi tests quá chậm (>5 phút)
- Chạy parallel nếu có `pytest-xdist`: `pytest -n auto`
- Dùng `-x` để fail fast
- Chia thành smaller test suites

## Keywords
integration test, chạy test, viết test, test API, test database, test system,
end-to-end test, e2e test, smoke test, kiểm tra hệ thống, test coverage,
test plan, test report, functional test, acceptance test, test auth,
test knowledge base, test document, test upload, test quota, test audit
