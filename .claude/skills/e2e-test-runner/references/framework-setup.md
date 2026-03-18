# Framework Setup — Cài đặt pytest + httpx cho API E2E Testing

---

## 1. pytest + httpx + pytest-asyncio — Setup cho RAG Service

### Cài đặt

```bash
# Đã có trong pyproject.toml [project.optional-dependencies.dev]
pip install pytest pytest-asyncio httpx

# Hoặc install dev dependencies
pip install -e ".[dev]"
```

### Cấu hình pytest: `pyproject.toml`

```toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
markers = [
    "e2e: End-to-end tests (chạy trên full stack)",
    "smoke: Smoke tests (quick health check)",
    "pipeline: Pipeline tests (cần Celery + Milvus + ES)",
    "query: Query/Retrieval tests (cần Milvus + ES)",
    "quota: Quota enforcement tests",
    "sharing: Multi-user sharing tests",
    "slow: Tests chạy lâu (> 30 giây)",
]
```

---

## 2. Docker Compose — Full Stack cho E2E

### docker-compose.yml (hiện tại)

Hệ thống hiện có 3 services:
- **PostgreSQL 15** — port 5432
- **Redis 7** — port 6379
- **MinIO** — port 9000 (API), 9001 (Console)

### docker-compose.e2e.yml (mở rộng cho tương lai)

```yaml
# docker-compose.e2e.yml — thêm services cho full pipeline E2E
# Dùng: docker compose -f docker-compose.yml -f docker-compose.e2e.yml up -d

services:
  # Milvus (tương lai)
  milvus-etcd:
    image: quay.io/coreos/etcd:v3.5.5
    environment:
      ETCD_AUTO_COMPACTION_MODE: revision
      ETCD_AUTO_COMPACTION_RETENTION: "1000"
      ETCD_QUOTA_BACKEND_BYTES: "4294967296"
    volumes:
      - ./docker-data/etcd:/etcd

  milvus-minio:
    image: minio/minio:latest
    environment:
      MINIO_ACCESS_KEY: minioadmin
      MINIO_SECRET_KEY: minioadmin
    command: minio server /minio_data

  milvus:
    image: milvusdb/milvus:v2.3-latest
    depends_on:
      - milvus-etcd
      - milvus-minio
    ports:
      - "19530:19530"
      - "9091:9091"
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9091/healthz"]
      interval: 10s
      timeout: 10s
      retries: 5

  # Elasticsearch (tương lai)
  elasticsearch:
    image: docker.elastic.co/elasticsearch/elasticsearch:8.12.0
    environment:
      - discovery.type=single-node
      - xpack.security.enabled=false
      - "ES_JAVA_OPTS=-Xms512m -Xmx512m"
    ports:
      - "9200:9200"
    healthcheck:
      test: ["CMD-SHELL", "curl -sf http://localhost:9200/_cluster/health"]
      interval: 10s
      timeout: 10s
      retries: 5

  # Celery Worker (tương lai)
  celery-worker:
    build: .
    command: celery -A app.worker worker --loglevel=info
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    environment:
      DATABASE_URL: postgresql+asyncpg://postgres:postgres@postgres:5432/rag_service
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
```

---

## 3. conftest.py cho E2E

```python
# tests/e2e/conftest.py
"""
Fixtures cho E2E tests — dùng real running services.
KHÁC với integration tests: không mock, không rollback, tất cả services phải chạy thật.
"""
import asyncio
import os
import uuid
from typing import AsyncGenerator

import httpx
import pytest

# ─── Cấu hình ───
E2E_BASE_URL = os.getenv("E2E_BASE_URL", "http://localhost:8000")
E2E_TIMEOUT = float(os.getenv("E2E_TIMEOUT", "30.0"))


# ─── Event loop ───
@pytest.fixture(scope="session")
def event_loop():
    """Dùng chung 1 event loop cho toàn session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ─── HTTP Client ───
@pytest.fixture(scope="session")
async def api_client() -> AsyncGenerator[httpx.AsyncClient, None]:
    """httpx client kết nối tới API server đang chạy."""
    async with httpx.AsyncClient(
        base_url=E2E_BASE_URL,
        timeout=E2E_TIMEOUT,
        follow_redirects=True,
    ) as client:
        yield client


# ─── Health Check ───
@pytest.fixture(scope="session", autouse=True)
async def wait_for_api(api_client: httpx.AsyncClient):
    """Chờ API server sẵn sàng trước khi chạy tests."""
    for attempt in range(30):
        try:
            resp = await api_client.get("/health")
            if resp.status_code == 200:
                return
        except httpx.ConnectError:
            pass
        await asyncio.sleep(2)
    pytest.fail(f"API server không sẵn sàng tại {E2E_BASE_URL} sau 60 giây")


# ─── Auth Fixtures ───
@pytest.fixture(scope="session")
async def test_user_data():
    """Dữ liệu user dùng cho toàn session."""
    unique = uuid.uuid4().hex[:8]
    return {
        "email": f"e2e-session-{unique}@test.com",
        "password": "E2eTestP@ss123!",
        "display_name": f"E2E Session User {unique}",
    }


@pytest.fixture(scope="session")
async def auth_headers(
    api_client: httpx.AsyncClient, test_user_data: dict
) -> dict:
    """Đăng ký + đăng nhập 1 lần, trả về auth headers cho toàn session."""
    resp = await api_client.post("/api/v1/auth/register", json=test_user_data)
    assert resp.status_code == 201, f"Register thất bại: {resp.text}"
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ─── Cleanup Helpers ───
@pytest.fixture
async def create_kb(api_client: httpx.AsyncClient, auth_headers: dict):
    """Factory fixture: tạo KB và tự cleanup sau test."""
    created_ids = []

    async def _create(name: str = None, description: str = "E2E test KB"):
        kb_name = name or f"E2E KB {uuid.uuid4().hex[:6]}"
        resp = await api_client.post(
            "/api/v1/knowledge-bases",
            headers=auth_headers,
            json={"name": kb_name, "description": description},
        )
        assert resp.status_code == 201
        kb_id = resp.json()["id"]
        created_ids.append(kb_id)
        return resp.json()

    yield _create

    # Cleanup
    for kb_id in created_ids:
        try:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
        except Exception:
            pass  # Bỏ qua lỗi cleanup


# ─── Unique Data Generator ───
@pytest.fixture
def unique_id():
    """Trả về unique identifier cho mỗi test."""
    return uuid.uuid4().hex[:8]
```

---

## 4. .env.e2e

```bash
# tests/e2e/.env.e2e — Cấu hình cho E2E test environment

# API Server
E2E_BASE_URL=http://localhost:8000
E2E_TIMEOUT=30.0

# Database (dùng DB riêng cho E2E nếu muốn)
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service_e2e

# Redis
REDIS_URL=redis://localhost:6379/1

# MinIO
MINIO_ENDPOINT=localhost:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=rag-e2e-test

# Milvus (tương lai)
# MILVUS_HOST=localhost
# MILVUS_PORT=19530

# Elasticsearch (tương lai)
# ES_HOST=http://localhost:9200
```

---

## 5. Health Check Wait Script

```bash
#!/bin/bash
# scripts/wait-for-e2e.sh — Chờ tất cả services sẵn sàng cho E2E

set -euo pipefail

echo "Đang chờ services khởi động cho E2E tests..."

# PostgreSQL
echo -n "PostgreSQL... "
timeout 30 bash -c 'until pg_isready -h localhost -p 5432 -U postgres 2>/dev/null; do sleep 1; done' \
  && echo "OK" || echo "FAILED"

# Redis
echo -n "Redis... "
timeout 30 bash -c 'until redis-cli -h localhost -p 6379 ping 2>/dev/null | grep -q PONG; do sleep 1; done' \
  && echo "OK" || echo "FAILED"

# MinIO
echo -n "MinIO... "
timeout 30 bash -c 'until curl -sf http://localhost:9000/minio/health/live 2>/dev/null; do sleep 1; done' \
  && echo "OK" || echo "FAILED"

# FastAPI
echo -n "FastAPI API... "
timeout 60 bash -c 'until curl -sf http://localhost:8000/health 2>/dev/null; do sleep 2; done' \
  && echo "OK" || echo "FAILED"

echo ""
echo "Tất cả services sẵn sàng!"
```

---

## 6. Thư mục chuẩn cho E2E tests

```
tests/
├── __init__.py
├── e2e/
│   ├── __init__.py
│   ├── conftest.py                 # Fixtures: client, auth, cleanup
│   ├── .env.e2e                    # Environment config
│   ├── helpers/
│   │   ├── __init__.py
│   │   ├── api_client.py           # BaseAPIClient, AuthClient, KBClient, DocClient
│   │   ├── data_builders.py        # build_user(), build_kb(), build_upload_file()
│   │   └── wait_utils.py           # poll_until(), wait_for_healthy()
│   ├── test_smoke.py               # P0: Health check + connectivity
│   ├── test_auth_flow.py           # P0: Register → Login → Refresh → Me
│   ├── test_kb_lifecycle.py        # P0: KB CRUD + permissions
│   ├── test_document_lifecycle.py  # P0: Upload → List → Delete → Restore
│   ├── test_ingestion_pipeline.py  # P1: Upload → Worker → Chunks
│   ├── test_query_flow.py          # P2: Search → RAG generation
│   ├── test_quota_enforcement.py   # P3: Rate limiting + quota
│   └── test_multi_user.py          # P3: Sharing + permissions
├── integration/                    # Integration tests (mock external)
│   └── ...
└── unit/                           # Unit tests
    └── ...
```

---

## 7. .gitignore bổ sung

```
# E2E test artifacts
tests/e2e/.env.e2e
tests/e2e/test-results/
tests/e2e/reports/

# Docker data
docker-data/
```

---

## 8. Cách chạy E2E tests

```bash
# 1. Start infrastructure
docker compose up -d --wait

# 2. Start API server (background)
uvicorn app.main:app --host 0.0.0.0 --port 8000 &

# 3. Chờ services sẵn sàng
bash scripts/wait-for-e2e.sh

# 4. Chạy E2E tests
pytest tests/e2e/ -v --tb=short

# 5. Chạy smoke tests chỉ
pytest tests/e2e/test_smoke.py -v

# 6. Chạy với markers
pytest tests/e2e/ -v -m "e2e and not slow"
pytest tests/e2e/ -v -m "smoke"

# 7. Cleanup
pkill -f "uvicorn app.main" || true
docker compose down -v
```

---

## 9. CI/CD — GitHub Actions

```yaml
# .github/workflows/e2e.yml
name: E2E Tests
on: [push, pull_request]

jobs:
  e2e:
    runs-on: ubuntu-latest

    services:
      postgres:
        image: postgres:15-alpine
        env:
          POSTGRES_USER: postgres
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: rag_service
        ports: ["5432:5432"]
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

      redis:
        image: redis:7-alpine
        ports: ["6379:6379"]
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5

    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Cài đặt dependencies
        run: pip install -e ".[dev]"

      - name: Chạy database migrations
        run: alembic upgrade head
        env:
          DATABASE_URL: postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service

      - name: Start API server
        run: |
          uvicorn app.main:app --host 0.0.0.0 --port 8000 &
          timeout 60 bash -c 'until curl -sf http://localhost:8000/health; do sleep 2; done'
        env:
          DATABASE_URL: postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service
          REDIS_URL: redis://localhost:6379/0

      - name: Chạy E2E tests
        run: pytest tests/e2e/ -v --tb=short --junitxml=e2e-results.xml
        env:
          E2E_BASE_URL: http://localhost:8000

      - name: Upload test results
        uses: actions/upload-artifact@v4
        if: always()
        with:
          name: e2e-results
          path: e2e-results.xml
```
