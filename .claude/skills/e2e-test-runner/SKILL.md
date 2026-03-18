---
name: e2e-test-runner
description: >
  Tự động phân tích hệ thống, viết End-to-End tests (E2E) cấp API và chạy chúng, tạo report kết quả chi tiết.
  E2E tests kiểm tra toàn bộ user journey qua API chains: từ API → Database → Worker → Storage → Response,
  đảm bảo hệ thống hoạt động đúng khi tất cả services chạy cùng nhau (full stack).
  Đây là backend API-only project (KHÔNG có frontend/UI) — dùng pytest + httpx để test.
  Sử dụng skill này khi user yêu cầu: viết E2E test, test user flows qua API, test luồng hoàn chỉnh,
  API chain test, full stack test, pipeline test, smoke test toàn hệ thống, regression test,
  acceptance test, hoặc bất kỳ dạng test nào mô phỏng hành vi người dùng thật qua API.
  Cũng trigger khi user nói "e2e", "end to end", "api e2e", "full stack test",
  "user journey test", "functional test", "scenario test", "test luồng", "test kịch bản",
  "pipeline test", "ingestion test", "retrieval test".
  Skill dùng pytest + pytest-asyncio + httpx cho API-level E2E testing.
  KHÔNG sử dụng browser testing (Playwright, Cypress, Selenium) — đây là API-only project.
---

# E2E Test Runner — API-Level E2E cho RAG Service

Skill giúp Claude Code tự động phân tích API user journeys trong hệ thống RAG Service,
viết E2E tests mô phỏng hành vi người dùng thật qua API, chạy tests trên full stack, và tạo report chi tiết.

## Khác biệt với Integration Test

| Aspect | Integration Test | E2E Test (API-level) |
|--------|-----------------|----------------------|
| Scope | 1-2 components kết nối | Toàn bộ hệ thống end-to-end qua API |
| Infrastructure | Mock external services | Tất cả services real (PostgreSQL, Redis, MinIO, Milvus, ES) |
| Speed | Nhanh (seconds) | Chậm hơn (seconds-minutes, chờ workers xử lý) |
| Mục đích | Verify tích hợp giữa components | Verify user journey hoàn chỉnh qua API chain |
| Test data | Dùng test DB riêng, rollback | Seed qua API, cleanup sau mỗi test |
| Ví dụ | Test service + DB | Register → Login → Tạo KB → Upload doc → Chờ ingestion → Query |

## Workflow tổng quan

```
Phase 0: Discover    → Detect services (FastAPI, PostgreSQL, MinIO, Redis, Celery, Milvus, ES)
Phase 1: Map Flows   → Xác định tất cả API user journeys cần test
Phase 2: Plan        → Tạo test plan theo priority (P0/P1/P2) + user review
Phase 3: Write       → Viết E2E test scripts bằng pytest + httpx
Phase 4: Execute     → Docker compose up (full stack) + chạy tests
Phase 5: Report      → Tạo báo cáo kết quả với API journey coverage
```

## Quy tắc vàng

- **Không chạy trên production.** Luôn xác nhận environment trước khi start services.
- **E2E tests chạy trên toàn bộ stack thật.** Không mock services — mục đích là test real system.
- **Mỗi test tự chứa (self-contained).** Tự tạo data qua API, tự cleanup, không phụ thuộc test khác.
- **Dùng pytest + httpx.** Đây là API-only project — KHÔNG dùng browser testing.
- **Chờ async operations đúng cách.** Poll status endpoint thay vì sleep cố định.
- **Capture API responses on failure.** Luôn log request/response khi test fail.

---

## Phase 0 — Discover System

### 0.1 Detect FastAPI application

```bash
# Tìm FastAPI app entry point
grep -rn "FastAPI\|app = " --include="*.py" . 2>/dev/null | \
  grep -v node_modules | grep -v test | head -10

# Tìm API routers
grep -rn "@router\.\|@app\.\|include_router" --include="*.py" . 2>/dev/null | \
  grep -v node_modules | grep -v test | head -20

# API prefix và version
grep -rn "prefix=" --include="*.py" . 2>/dev/null | \
  grep -v node_modules | grep -v test | head -10
```

### 0.2 Detect Docker Compose services

```bash
# Docker services + ports
if [ -f "docker-compose.yml" ] || [ -f "docker-compose.yaml" ]; then
  echo "=== Docker Services ==="
  grep -E "^\s+\w+:" docker-compose*.yml | grep -v "#" | head -20
  echo "=== Ports ==="
  grep -iE "ports:" -A2 docker-compose*.yml 2>/dev/null | head -20
  echo "=== Health checks ==="
  grep -iE "healthcheck:" -A5 docker-compose*.yml 2>/dev/null | head -30
fi
```

### 0.3 Detect backend services và connections

```bash
# Database connection
grep -rn -iE "(DATABASE_URL|POSTGRES|SQLALCHEMY)" \
  --include="*.py" --include="*.env*" --include="*.toml" \
  . 2>/dev/null | grep -v node_modules | grep -v test | head -10

# Redis connection
grep -rn -iE "(REDIS_URL|REDIS_HOST|redis://)" \
  --include="*.py" --include="*.env*" \
  . 2>/dev/null | grep -v node_modules | head -5

# MinIO / S3 connection
grep -rn -iE "(MINIO|S3_|AWS_|BUCKET)" \
  --include="*.py" --include="*.env*" \
  . 2>/dev/null | grep -v node_modules | head -5

# Celery workers
grep -rn -iE "(celery|worker|task)" \
  --include="*.py" \
  . 2>/dev/null | grep -v node_modules | grep -v test | head -10

# Milvus connection
grep -rn -iE "(MILVUS|milvus)" \
  --include="*.py" --include="*.env*" \
  . 2>/dev/null | grep -v node_modules | head -5

# Elasticsearch connection
grep -rn -iE "(ELASTICSEARCH|ELASTIC|ES_HOST)" \
  --include="*.py" --include="*.env*" \
  . 2>/dev/null | grep -v node_modules | head -5
```

### 0.4 Detect API endpoints

```bash
# Tất cả API endpoints
grep -rn "@router\.\(get\|post\|put\|patch\|delete\)" \
  --include="*.py" . 2>/dev/null | \
  grep -v node_modules | grep -v test | head -30
```

### 0.5 Detect authentication flow

```bash
# Auth endpoints
grep -rn -iE "(login|register|refresh|auth)" \
  --include="*.py" . 2>/dev/null | \
  grep -iE "(route|path|router|app\.(post|get))" | \
  grep -v node_modules | grep -v test | head -15

# JWT / Token config
grep -rn -iE "(JWT|TOKEN|SECRET_KEY|ALGORITHM)" \
  --include="*.py" --include="*.env*" \
  . 2>/dev/null | grep -v node_modules | grep -v test | head -10
```

### 0.6 Detect existing test setup

```bash
# Test framework
grep -rn -iE "(pytest|httpx|TestClient)" \
  --include="*.py" --include="*.toml" --include="*.cfg" \
  . 2>/dev/null | grep -v node_modules | head -10

# Existing E2E tests
find . -type f -name "*.py" \( -path "*/e2e/*" -o -name "*e2e*" \) \
  ! -path "*/.git/*" 2>/dev/null | head -20

# conftest files
find . -name "conftest.py" ! -path "*/.git/*" 2>/dev/null | head -10
```

### 0.7 Tổng hợp Discovery

Sau khi scan, tổng hợp thành bảng:

| Aspect | Detected |
|--------|----------|
| **API Framework** | FastAPI + uvicorn |
| **API Base URL** | http://localhost:8000 |
| **API Prefix** | /api/v1 |
| **Database** | PostgreSQL 15 (port 5432) |
| **Cache / Queue** | Redis 7 (port 6379) |
| **File Storage** | MinIO (port 9000/9001) |
| **Vector DB** | Milvus 2.3+ (khi có) |
| **Fulltext Search** | Elasticsearch 8.x (khi có) |
| **Task Workers** | Celery (khi có) |
| **Auth Method** | JWT (access + refresh token) |
| **Docker Compose** | Có (PostgreSQL, Redis, MinIO) |
| **Test Framework** | pytest + pytest-asyncio + httpx |
| **Existing E2E Tests** | {count} |

---

## Phase 1 — Map API User Journeys

Mục tiêu: Xác định TẤT CẢ user journeys cấp API cần E2E test.

### 1.1 Phân tích API Endpoints

```bash
# Liệt kê tất cả routes
grep -rn "@router\.\(get\|post\|put\|patch\|delete\)" \
  --include="*.py" app/ 2>/dev/null | head -40

# Group by router/module
for f in app/api/v1/*.py; do
  echo "=== $(basename $f) ==="
  grep -n "@router\." "$f" 2>/dev/null
done
```

### 1.2 Classify Journeys theo Priority

| Priority | Criteria | Ví dụ trong RAG Service |
|----------|----------|------------------------|
| **P0 — Critical** | Auth + Core CRUD | Register, Login, Tạo KB, Upload doc |
| **P1 — High** | Pipeline + Processing | Ingestion pipeline, Document processing |
| **P2 — Medium** | Query + Retrieval | Search KB, RAG generation, Hybrid search |
| **P3 — Low** | Admin + Edge cases | Audit logs, Quota enforcement, Error recovery |

### 1.3 Map journey → test scenarios

Mỗi journey chia thành scenarios:

```
Journey: Auth → KB → Document Upload
  Scenario 1 (Happy): Register → Login → Create KB → Upload doc → Verify in list
  Scenario 2 (Unauthorized): Upload doc without token → 401
  Scenario 3 (Not Found): Upload to non-existent KB → 404
  Scenario 4 (Validation): Upload invalid file type → 422
  Scenario 5 (Quota): Upload quá giới hạn → 429/403
```

**Output Phase 1**: Journey map đầy đủ, sẵn sàng cho test plan.

---

## Phase 2 — Test Plan

Tạo test plan, trình user review trước khi viết code.

```markdown
## E2E Test Plan — RAG Service QuickWin

### Environment
- API: http://localhost:8000
- PostgreSQL: localhost:5432
- Redis: localhost:6379
- MinIO: localhost:9000
- Start command: docker compose up -d && uvicorn app.main:app

### Framework: pytest + pytest-asyncio + httpx

### Test Suites

#### Suite 1: Authentication (P0) — {N} scenarios
| # | Scenario | API Steps | Expected |
|---|----------|-----------|----------|
| 1 | Register + Login | POST /register → POST /login | 201 + tokens |
| 2 | Access protected | GET /me with token | 200 + user info |
| 3 | Refresh token | POST /refresh | New access_token |
| 4 | Invalid token | GET /me with bad token | 401 |

#### Suite 2: Knowledge Base CRUD (P0) — {N} scenarios
| # | Scenario | API Steps | Expected |
|---|----------|-----------|----------|
| 1 | Full CRUD | POST → GET → PUT → DELETE /knowledge-bases | 201, 200, 200, 204 |

#### Suite 3: Document Lifecycle (P0) — {N} scenarios
...

#### Suite 4: Ingestion Pipeline (P1) — {N} scenarios
...

#### Suite 5: Query / Retrieval (P2) — {N} scenarios
...

### Shared Setup
- [ ] Auth token helper (register + login, trả về token)
- [ ] Test data builders (build_user, build_kb, build_file)
- [ ] Cleanup after each test
- [ ] Health check wait trước khi chạy tests

### Estimated: {N} tests, ~{M} minutes runtime
```

**Luôn hỏi user** confirm trước khi sang Phase 3.

---

## Phase 3 — Write E2E Tests

Đọc `references/test-patterns.md` cho patterns chi tiết.
Đọc `templates/page-objects.md` cho API Client Helper templates.

### 3.1 Nguyên tắc viết API E2E tests

**Dùng httpx.AsyncClient:**
```python
async with httpx.AsyncClient(base_url="http://localhost:8000") as client:
    response = await client.post("/api/v1/auth/login", json={...})
    assert response.status_code == 200
```

**Không dùng fixed waits — poll thay vì sleep:**
```python
# SAI
await asyncio.sleep(10)

# DUNG — poll status endpoint
for _ in range(30):
    resp = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
    if resp.json()["status"] == "processed":
        break
    await asyncio.sleep(1)
else:
    pytest.fail("Document processing timed out")
```

**Auth token reuse:** Login 1 lần qua fixture, dùng token cho mọi test trong session.

**Test data isolation:** Mỗi test tạo data riêng qua API, cleanup sau khi xong.

### 3.2 File structure cần tạo

```
tests/e2e/
├── conftest.py                 # Fixtures: client, auth, cleanup
├── helpers/
│   ├── __init__.py
│   ├── api_client.py           # BaseAPIClient, AuthClient, KBClient, DocClient
│   ├── data_builders.py        # build_user(), build_kb(), build_upload_file()
│   └── wait_utils.py           # poll_until(), wait_for_healthy()
├── test_smoke.py               # Health check + basic connectivity
├── test_auth_flow.py           # Register → Login → Refresh → Me
├── test_kb_lifecycle.py        # KB CRUD + permissions
├── test_document_lifecycle.py  # Upload → List → Delete → Trash/Restore
├── test_ingestion_pipeline.py  # Upload → Worker → Chunks (tương lai)
├── test_query_flow.py          # Search → RAG generation (tương lai)
├── test_quota_enforcement.py   # Rate limiting + quota
└── test_multi_user.py          # Sharing + permissions
```

### 3.3 Thứ tự viết

```
1. conftest.py — fixtures (client, auth, cleanup)
2. helpers/ — API clients + data builders
3. test_smoke.py — hệ thống có sống không
4. test_auth_flow.py — auth journey hoàn chỉnh
5. test_kb_lifecycle.py — KB CRUD P0
6. test_document_lifecycle.py — Document P0
7. test_ingestion_pipeline.py — Pipeline P1 (khi có Celery)
8. test_query_flow.py — Query P2 (khi có Milvus + ES)
9. test_quota_enforcement.py — Quota P3
10. test_multi_user.py — Sharing P3
```

### 3.4 Auth Token Reuse (quan trọng nhất)

Không register + login mỗi test — quá chậm. Login 1 lần, save token, reuse:

```python
# tests/e2e/conftest.py
import httpx
import pytest
import uuid

BASE_URL = "http://localhost:8000"


@pytest.fixture(scope="session")
def base_url():
    return BASE_URL


@pytest.fixture(scope="session")
async def api_client(base_url):
    async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
async def auth_headers(api_client):
    """Đăng ký + đăng nhập 1 lần, trả về headers có token."""
    unique = uuid.uuid4().hex[:8]
    user_data = {
        "email": f"e2e-{unique}@test.com",
        "password": "E2eTestP@ss123!",
        "display_name": f"E2E User {unique}",
    }
    # Register
    resp = await api_client.post("/api/v1/auth/register", json=user_data)
    assert resp.status_code == 201, f"Register failed: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

### 3.5 Smoke Test

```python
# tests/e2e/test_smoke.py
import pytest


@pytest.mark.e2e
class TestSmoke:
    async def test_health_check(self, api_client):
        resp = await api_client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"

    async def test_api_reachable(self, api_client):
        resp = await api_client.get("/docs")
        assert resp.status_code == 200
```

---

## Phase 4 — Execute Tests

### 4.1 Start toàn bộ hệ thống

```bash
# Start infrastructure services
docker compose up -d --wait
docker compose ps  # verify tất cả healthy

# Chờ services sẵn sàng
timeout 60 bash -c 'until curl -sf http://localhost:5432 2>/dev/null || pg_isready -h localhost -p 5432; do sleep 2; done'

# Start FastAPI app
uvicorn app.main:app --host 0.0.0.0 --port 8000 &

# Chờ API sẵn sàng
timeout 60 bash -c 'until curl -sf http://localhost:8000/health; do sleep 2; done'
echo "Tất cả services sẵn sàng"
```

### 4.2 Run tests

```bash
# Toàn bộ E2E suite
pytest tests/e2e/ -v --tb=short

# Smoke only
pytest tests/e2e/test_smoke.py -v

# Một file cụ thể
pytest tests/e2e/test_auth_flow.py -v

# Với output chi tiết
pytest tests/e2e/ -v --tb=long -s

# Chạy theo marker
pytest tests/e2e/ -v -m "e2e and not slow"
```

### 4.3 On failure — debug

```bash
# Chạy lại test fail với output chi tiết
pytest tests/e2e/test_auth_flow.py -v --tb=long -s

# Chạy 1 test cụ thể
pytest tests/e2e/test_auth_flow.py::TestAuthFlow::test_login_with_valid_credentials -v -s

# Kiểm tra services
docker compose ps
docker compose logs postgres --tail 20
docker compose logs redis --tail 20
curl -s http://localhost:8000/health | python -m json.tool
```

### 4.4 Cleanup

```bash
# Dừng FastAPI
pkill -f "uvicorn app.main"

# Dừng Docker services
docker compose down -v

# Xoá test data
rm -rf test-results/
```

---

## Phase 5 — Report

Đọc `references/report-template.md` cho template.

Tạo report tại `E2E_TEST_REPORT.md`. Report bao gồm:

```
1. Summary (pass/fail/skip, runtime, services tested)
2. Environment (API URL, Docker services, framework version)
3. Service Health Status (PostgreSQL, Redis, MinIO, Milvus, ES)
4. API Journey Coverage Map (journeys tested vs not tested)
5. Results by Suite
   - Auth Flows
   - KB Management
   - Document Lifecycle
   - Pipeline E2E (nếu có)
   - Query Flows (nếu có)
6. API Response Time Metrics (P50, P95, P99)
7. Pipeline Processing Time (upload → processed)
8. Failed Tests (kèm request/response, root cause)
9. Journeys NOT Covered
10. Recommendations (immediate / short-term / long-term)
11. How to Re-run (exact commands)
12. Test Files Created
```

---

## Chế độ hoạt động

| Mode | Phases | Khi nào dùng |
|------|--------|-------------|
| Full Pipeline | 0→5 | "Viết và chạy E2E test cho hệ thống" |
| Write Only | 0→3 | "Viết E2E tests" (không chạy) |
| Run Only | 0, 4, 5 | "Chạy E2E tests đã có" |
| Smoke Test | 0, 4 (smoke), 5 | "Quick health check hệ thống" |
| Journey Test | 0, 3 (1 journey), 4, 5 | "Test luồng cụ thể" |

---

## Xử lý edge cases

### Services chưa có (Milvus, ES, Celery)
- Bỏ qua tests liên quan, đánh dấu `@pytest.mark.skip(reason="Milvus chưa có")`
- Viết test structure sẵn, skip cho đến khi service có
- Ghi rõ trong report những journeys chưa test được

### Docker Compose chưa có tất cả services
- Chỉ test với services hiện có (PostgreSQL, Redis, MinIO)
- Pipeline tests skip nếu thiếu Milvus / ES / Celery
- Health check chỉ check services có trong docker-compose.yml

### Không có Docker
- Start services thủ công
- Dùng SQLite cho testing (nếu cần)
- Ghi limitations trong report

### Async operations (Celery workers)
- Poll status endpoint với timeout
- Dùng exponential backoff
- Fail test nếu timeout > threshold

## Keywords
e2e test, end-to-end test, api e2e, full stack test, api chain test,
user journey, functional test, smoke test, regression test, acceptance test,
pipeline test, ingestion test, retrieval test, test luồng, test kịch bản,
pytest, httpx, fastapi test, rag test
