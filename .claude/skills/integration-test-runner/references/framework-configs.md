# Cấu hình Framework — Setup guide cho pytest + FastAPI + RAG Service

Dùng file này khi cần setup test framework từ đầu hoặc fix config hiện có.
Tất cả config dành riêng cho RAG Service QuickWin (Python 3.12+, FastAPI, PostgreSQL, MinIO, Redis).

---

## 1. Dependencies — pyproject.toml

### Cài đặt dev dependencies

```bash
# Cài từ pyproject.toml
pip install -e ".[dev]"

# Hoặc cài thủ công
pip install pytest pytest-asyncio httpx
pip install faker respx factory-boy  # Test data + HTTP mocking
pip install pytest-cov               # Coverage report
pip install testcontainers           # Nếu dùng auto containers
```

### Cấu hình pyproject.toml

```toml
[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.24.0",
    "httpx>=0.28.0",
    "ruff>=0.8.0",
    "faker>=28.0.0",
    "respx>=0.22.0",
    "pytest-cov>=5.0.0",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
markers = [
    "integration: Integration tests — test tương tác giữa các thành phần",
    "e2e: End-to-end tests — test luồng hoàn chỉnh",
    "slow: Tests chạy lâu (>10s)",
]
filterwarnings = [
    "ignore::DeprecationWarning",
]
```

---

## 2. conftest.py — Global fixtures

### tests/conftest.py (root)

```python
"""
Fixtures dùng chung cho tất cả tests trong RAG Service.
- test_engine: SQLAlchemy async engine kết nối test DB
- db_session: Async session với auto-rollback
- client: httpx AsyncClient qua ASGITransport
- auth_headers: Headers với JWT token hợp lệ
"""
import os
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import text
from httpx import AsyncClient, ASGITransport

# Đặt environment variables TRƯỚC khi import app
os.environ.setdefault("ENV", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://test:test@localhost:5433/rag_test"
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6380/1")
os.environ.setdefault("MINIO_ENDPOINT", "localhost:9002")
os.environ.setdefault("MINIO_ACCESS_KEY", "minioadmin")
os.environ.setdefault("MINIO_SECRET_KEY", "minioadmin")
os.environ.setdefault("MINIO_BUCKET", "test-rag-storage")
os.environ.setdefault("MINIO_SECURE", "false")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-only-for-testing-min32chars")
os.environ.setdefault("JWT_ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "15")
os.environ.setdefault("REFRESH_TOKEN_EXPIRE_DAYS", "7")

from app.main import app
from app.database import get_db
from app.models.base import Base

# ─── Test Database URL ───
TEST_DATABASE_URL = os.environ["DATABASE_URL"]


# ─── Session-scoped: engine + schema ───

@pytest.fixture(scope="session")
async def test_engine():
    """Tạo engine kết nối test DB — tạo tables khi start, drop khi end."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


# ─── Function-scoped: session + cleanup ───

@pytest.fixture
async def db_session(test_engine):
    """Async session cho mỗi test — auto-rollback sau khi test xong."""
    async_session = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        async with session.begin():
            yield session
            await session.rollback()


@pytest.fixture
async def clean_db_session(test_engine):
    """Session với truncate tables — dùng khi cần commit data (API tests)."""
    async_session = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )
    async with async_session() as session:
        yield session
    # Cleanup: truncate tất cả tables
    async with async_session() as session:
        async with session.begin():
            # Lấy danh sách tables, truncate theo thứ tự đúng (FK constraints)
            tables = [
                "audit_logs", "pipeline_runs", "retrieval_pipelines",
                "ingestion_pipelines", "chunks", "uploaded_documents",
                "kb_permissions", "knowledge_bases", "user_roles", "users"
            ]
            for table in tables:
                try:
                    await session.execute(text(f'TRUNCATE TABLE "{table}" CASCADE'))
                except Exception:
                    pass  # Table chưa tồn tại — OK
            await session.commit()


# ─── HTTP Client ───

@pytest.fixture
async def client(db_session):
    """httpx AsyncClient qua ASGITransport — override DB dependency."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def api_client(clean_db_session):
    """Client dùng clean_db_session — cho API tests cần commit."""
    async def override_get_db():
        yield clean_db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ─── Auth Helpers ───

@pytest.fixture
async def auth_headers(api_client):
    """Tạo user + login → trả về auth headers."""
    from faker import Faker
    fake = Faker()
    email = fake.email()

    await api_client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "TestP@ss123!",
        "full_name": "Test User",
    })
    resp = await api_client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "TestP@ss123!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
async def second_user_headers(api_client):
    """Tạo user thứ 2 — cho access control tests."""
    from faker import Faker
    fake = Faker()
    email = fake.email()

    await api_client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "TestP@ss456!",
        "full_name": "Second User",
    })
    resp = await api_client.post("/api/v1/auth/login", json={
        "email": email,
        "password": "TestP@ss456!",
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
```

### tests/integration/conftest.py

```python
"""
Fixtures riêng cho integration tests.
Kế thừa fixtures từ tests/conftest.py.
"""
import pytest


@pytest.fixture
async def kb_with_docs(api_client, auth_headers):
    """Fixture tạo sẵn KB + 2 documents — tiết kiệm setup cho nhiều tests."""
    # Tạo KB
    kb_resp = await api_client.post("/api/v1/knowledge-bases",
        json={"name": "Fixture KB", "description": "For testing"},
        headers=auth_headers)
    kb_id = kb_resp.json()["id"]

    # Upload 2 documents
    doc_ids = []
    for i in range(2):
        doc_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"file": (f"test_{i}.txt", f"Content {i}".encode(), "text/plain")},
            headers=auth_headers)
        doc_ids.append(doc_resp.json()["id"])

    return {"kb_id": kb_id, "doc_ids": doc_ids}
```

---

## 3. Docker Compose cho Test Infrastructure

### docker-compose.test.yml (port riêng, không conflict với dev)

```yaml
services:
  test-postgres:
    image: postgres:15-alpine
    container_name: rag-test-postgres
    environment:
      POSTGRES_DB: rag_test
      POSTGRES_USER: test
      POSTGRES_PASSWORD: test
    ports:
      - "5433:5432"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U test"]
      interval: 2s
      timeout: 5s
      retries: 10
    tmpfs:
      - /var/lib/postgresql/data  # RAM-based — tests nhanh hơn

  test-redis:
    image: redis:7-alpine
    container_name: rag-test-redis
    ports:
      - "6380:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 5s
      retries: 10

  test-minio:
    image: minio/minio:latest
    container_name: rag-test-minio
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9002:9000"
      - "9003:9001"
    command: server /data --console-address ":9001"
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 5s
      timeout: 5s
      retries: 10
    tmpfs:
      - /data
```

### Start/Stop scripts

```bash
# Start test infrastructure
docker compose -f docker-compose.test.yml up -d --wait

# Kiểm tra services ready
docker compose -f docker-compose.test.yml ps

# Chạy tests
pytest tests/integration/ -v --tb=long

# Stop + cleanup
docker compose -f docker-compose.test.yml down -v --remove-orphans
```

---

## 4. .env.test

```bash
# ─── App ───
APP_NAME=RAG Service QuickWin (Test)
APP_VERSION=0.1.0
DEBUG=false
ENV=test

# ─── Database (test port 5433) ───
DATABASE_URL=postgresql+asyncpg://test:test@localhost:5433/rag_test

# ─── Redis (test port 6380, DB 1) ───
REDIS_URL=redis://localhost:6380/1

# ─── MinIO (test port 9002) ───
MINIO_ENDPOINT=localhost:9002
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=minioadmin
MINIO_BUCKET=test-rag-storage
MINIO_SECURE=false

# ─── JWT ───
JWT_SECRET_KEY=test-secret-key-only-for-testing-min32chars
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7

# ─── Quota (giá trị nhỏ cho test) ───
MAX_KB_PER_USER=5
MAX_STORAGE_GB=1
MAX_DOCS_PER_KB=10
MAX_DOC_SIZE_MB=5
QUERY_RATE_PER_MINUTE=10
```

---

## 5. Lệnh chạy tests

```bash
# ─── Tất cả tests ───
pytest tests/ -v --tb=long

# ─── Chỉ integration tests ───
pytest tests/integration/ -v --tb=long

# ─── Theo marker ───
pytest -m integration -v --tb=long
pytest -m "not slow" -v --tb=long

# ─── Theo file ───
pytest tests/integration/test_auth_api.py -v --tb=long

# ─── Theo test function ───
pytest tests/integration/test_auth_api.py::test_register_success -v

# ─── Với coverage ───
pytest tests/integration/ -v --tb=long --cov=app --cov-report=term-missing

# ─── Fail fast (dừng ngay khi có lỗi đầu tiên) ───
pytest tests/integration/ -v --tb=long -x

# ─── Verbose output + logging ───
pytest tests/integration/ -v --tb=long -s --log-cli-level=DEBUG

# ─── Chạy parallel (cần pytest-xdist) ───
pytest tests/integration/ -v -n auto
```

---

## 6. Khi nào dùng gì?

| Tình huống | Khuyến nghị |
|-----------|-------------|
| CI pipeline, cần reproducible | Docker Compose (docker-compose.test.yml) |
| Local dev, muốn đơn giản | Dùng docker-compose.yml hiện có (dev DB) |
| Không có Docker | SQLite in-memory + mock MinIO/Redis |
| Chỉ test API layer | httpx AsyncClient + mock all dependencies |
| Test DB operations | Real PostgreSQL container + transaction rollback |
| Test file upload | Real MinIO container hoặc mock minio client |
| Test quota/rate limit | Real Redis container hoặc fakeredis |
