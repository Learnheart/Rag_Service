# Chiến lược Test — Chi tiết patterns cho từng loại integration trong RAG Service

Mỗi section bao gồm: chiến lược test, setup, code patterns, và các lỗi hay gặp.
Tất cả ví dụ code sử dụng Python + FastAPI + pytest + httpx.

---

## 1. Database Integration Tests (PostgreSQL + SQLAlchemy Async)

### Chiến lược: Real PostgreSQL qua Docker Compose (ưu tiên)

**Tại sao dùng real DB thay vì mock**: ORM behaviors, constraints, triggers, indexes — tất cả
chỉ hoạt động đúng với real PostgreSQL. Mock DB bỏ lỡ rất nhiều bugs thực tế. Đặc biệt với
asyncpg + SQLAlchemy async, nhiều edge cases chỉ xuất hiện với real DB.

### Setup Patterns

#### Cách 1: Docker Compose (khuyến nghị cho RAG Service)

```python
# tests/conftest.py
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from app.models.base import Base
from app.database import get_db
from app.main import app

TEST_DATABASE_URL = "postgresql+asyncpg://test:test@localhost:5433/rag_test"

@pytest.fixture(scope="session")
async def test_engine():
    """Tạo engine kết nối test database — dùng chung cả session."""
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest.fixture
async def db_session(test_engine):
    """Mỗi test dùng 1 session riêng — rollback sau khi test xong."""
    async_session = async_sessionmaker(test_engine, expire_on_commit=False)
    async with async_session() as session:
        async with session.begin():
            yield session
            await session.rollback()
```

#### Cách 2: Testcontainers (tự động quản lý container)

```python
# tests/conftest.py
import pytest
from testcontainers.postgres import PostgresContainer
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from app.models.base import Base

@pytest.fixture(scope="session")
def postgres_container():
    """Start PostgreSQL container tự động — stop khi test xong."""
    with PostgresContainer("postgres:15-alpine") as postgres:
        yield postgres

@pytest.fixture(scope="session")
async def test_engine(postgres_container):
    # Chuyển URL sync → async
    url = postgres_container.get_connection_url()
    async_url = url.replace("postgresql://", "postgresql+asyncpg://")
    engine = create_async_engine(async_url, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()
```

### Database Test Patterns cho RAG Service

**1. User CRUD tests:**
```python
@pytest.mark.asyncio
async def test_create_user(db_session):
    """Tạo user mới → verify trong DB."""
    from app.models.user import User
    from app.services.auth import hash_password

    user = User(
        email="test@example.com",
        hashed_password=hash_password("TestPass123!"),
        full_name="Test User",
    )
    db_session.add(user)
    await db_session.flush()

    assert user.id is not None
    assert user.email == "test@example.com"
    assert user.is_active is True
```

**2. Constraint tests:**
```python
@pytest.mark.asyncio
async def test_duplicate_email_raises_error(db_session):
    """Email trùng lặp → IntegrityError."""
    from sqlalchemy.exc import IntegrityError
    from app.models.user import User

    user1 = User(email="dup@test.com", hashed_password="hash1")
    db_session.add(user1)
    await db_session.flush()

    user2 = User(email="dup@test.com", hashed_password="hash2")
    db_session.add(user2)
    with pytest.raises(IntegrityError):
        await db_session.flush()
```

**3. Relationship tests:**
```python
@pytest.mark.asyncio
async def test_kb_belongs_to_user(db_session):
    """KnowledgeBase phải thuộc về 1 User."""
    from app.models.user import User
    from app.models.knowledge_base import KnowledgeBase

    user = User(email="owner@test.com", hashed_password="hash")
    db_session.add(user)
    await db_session.flush()

    kb = KnowledgeBase(name="Test KB", owner_id=user.id)
    db_session.add(kb)
    await db_session.flush()

    assert kb.owner_id == user.id
```

**4. Cascade delete tests:**
```python
@pytest.mark.asyncio
async def test_delete_kb_cascades_documents(db_session):
    """Xoá KB → documents liên quan cũng bị xoá (nếu cascade)."""
    # Setup: tạo user → KB → document
    # Act: delete KB
    # Assert: document không còn trong DB
```

### Lỗi hay gặp

- **Shared test data giữa tests** → gây flaky tests. Mỗi test tự tạo data riêng.
- **Không rollback** → data tích luỹ, later tests fail vì unique constraints.
- **Async session đã đóng** → Lỗi `Session is closed`. Kiểm tra fixture lifecycle.
- **Schema drift** → Alembic migration files khác với models. Chạy migration check trước.
- **Event loop conflict** → Dùng `pytest-asyncio` với `asyncio_mode = "auto"` trong pyproject.toml.

---

## 2. API Integration Tests (FastAPI + httpx AsyncClient)

### Chiến lược: httpx AsyncClient + ASGITransport — không cần start server thật

#### Setup Pattern (chuẩn cho RAG Service)

```python
# tests/conftest.py
import pytest
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db

@pytest.fixture
async def client(db_session):
    """Test client dùng httpx + ASGITransport — override DB dependency."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
```

#### Auth API Tests

```python
# tests/integration/test_auth_api.py
import pytest
from faker import Faker

fake = Faker()

@pytest.mark.asyncio
async def test_register_success(client):
    """Đăng ký thành công → 201 + user info."""
    email = fake.email()
    response = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": "StrongP@ss123",
        "full_name": "Test User",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == email
    assert "id" in data
    assert "password" not in data  # Không trả về password

@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    """Đăng ký trùng email → 409."""
    email = fake.email()
    # Đăng ký lần 1
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "Pass123!"
    })
    # Đăng ký lần 2 cùng email
    response = await client.post("/api/v1/auth/register", json={
        "email": email, "password": "Pass456!"
    })
    assert response.status_code == 409

@pytest.mark.asyncio
async def test_login_success(client):
    """Login đúng credentials → 200 + tokens."""
    email = fake.email()
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestP@ss123"
    })
    response = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "TestP@ss123"
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "refresh_token" in data

@pytest.mark.asyncio
async def test_login_wrong_password(client):
    """Login sai password → 401."""
    email = fake.email()
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "CorrectP@ss123"
    })
    response = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "WrongPassword!"
    })
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_me_with_valid_token(client):
    """GET /auth/me với valid token → 200 + user info."""
    email = fake.email()
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestP@ss123"
    })
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "TestP@ss123"
    })
    token = login_resp.json()["access_token"]

    response = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 200
    assert response.json()["email"] == email

@pytest.mark.asyncio
async def test_me_without_token(client):
    """GET /auth/me không có token → 401."""
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401
```

#### Knowledge Base API Tests

```python
# tests/integration/test_knowledge_base_api.py
import pytest
from faker import Faker

fake = Faker()

@pytest.fixture
async def auth_headers(client):
    """Fixture tạo user + login → trả về auth headers."""
    email = fake.email()
    await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestP@ss123", "full_name": "KB Tester"
    })
    resp = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "TestP@ss123"
    })
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}

@pytest.mark.asyncio
async def test_create_knowledge_base(client, auth_headers):
    """Tạo KB mới → 201 + KB info."""
    response = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": "Test KB", "description": "Mô tả test"},
        headers=auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test KB"
    assert "id" in data

@pytest.mark.asyncio
async def test_list_knowledge_bases(client, auth_headers):
    """List KBs → 200 + chỉ trả về KB của user hiện tại."""
    # Tạo 2 KBs
    await client.post("/api/v1/knowledge-bases",
        json={"name": "KB 1"}, headers=auth_headers)
    await client.post("/api/v1/knowledge-bases",
        json={"name": "KB 2"}, headers=auth_headers)

    response = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 2

@pytest.mark.asyncio
async def test_get_knowledge_base_by_id(client, auth_headers):
    """GET KB theo ID → 200 + đúng KB."""
    create_resp = await client.post("/api/v1/knowledge-bases",
        json={"name": "My KB"}, headers=auth_headers)
    kb_id = create_resp.json()["id"]

    response = await client.get(
        f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == kb_id

@pytest.mark.asyncio
async def test_update_knowledge_base(client, auth_headers):
    """PUT KB → 200 + name updated."""
    create_resp = await client.post("/api/v1/knowledge-bases",
        json={"name": "Old Name"}, headers=auth_headers)
    kb_id = create_resp.json()["id"]

    response = await client.put(
        f"/api/v1/knowledge-bases/{kb_id}",
        json={"name": "New Name"},
        headers=auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["name"] == "New Name"

@pytest.mark.asyncio
async def test_delete_knowledge_base(client, auth_headers):
    """DELETE KB → soft delete."""
    create_resp = await client.post("/api/v1/knowledge-bases",
        json={"name": "To Delete"}, headers=auth_headers)
    kb_id = create_resp.json()["id"]

    response = await client.delete(
        f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert response.status_code in (200, 204)

    # Verify: GET lại → 404 hoặc is_deleted=True
    get_resp = await client.get(
        f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert get_resp.status_code == 404 or get_resp.json().get("is_deleted") is True
```

### API Test Patterns

**1. Happy path per endpoint:**
```
Mỗi endpoint cần test: correct status code, response body structure,
database side effects, audit log entries (nếu có)
```

**2. Authentication tests:**
```
Test: Không có token → 401
Test: Token hết hạn → 401
Test: Token sai format → 401
Test: Token hợp lệ → 200/201
```

**3. Validation tests:**
```
Test: Thiếu required fields → 422
Test: Field type sai → 422
Test: Giá trị ngoài range (tên quá dài, email sai format) → 422
```

**4. Access control tests:**
```
Test: User A không truy cập được KB của User B → 403/404
Test: User chỉ thấy resources của mình trong list → filtered list
```

### Lỗi hay gặp

- **Dependency override không cleanup** → test sau bị ảnh hưởng. Luôn `app.dependency_overrides.clear()`.
- **Event loop khác nhau giữa fixtures** → Dùng `scope="session"` cho engine, scope default cho session.
- **Response body khác cấu trúc mong đợi** → Kiểm tra actual response trước khi assert.

---

## 3. MinIO Integration Tests (File Storage)

### Chiến lược: Real MinIO container (ưu tiên) hoặc mock

#### Setup với MinIO container

```python
# tests/integration/conftest.py
import pytest
from minio import Minio

@pytest.fixture(scope="session")
def minio_client():
    """Kết nối MinIO test instance."""
    client = Minio(
        "localhost:9002",  # Port khác production
        access_key="minioadmin",
        secret_key="minioadmin",
        secure=False,
    )
    bucket = "test-rag-storage"
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)
    yield client
    # Cleanup: xoá tất cả objects trong test bucket
    objects = client.list_objects(bucket, recursive=True)
    for obj in objects:
        client.remove_object(bucket, obj.object_name)
    client.remove_bucket(bucket)
```

#### Mock MinIO cho unit-level integration

```python
from unittest.mock import AsyncMock, MagicMock, patch

@pytest.fixture
def mock_minio():
    """Mock MinIO client — không cần container."""
    with patch("app.services.minio_client.minio_client") as mock:
        mock.put_object = MagicMock(return_value=None)
        mock.get_object = MagicMock()
        mock.remove_object = MagicMock()
        mock.bucket_exists = MagicMock(return_value=True)
        yield mock
```

### MinIO Test Patterns

```python
@pytest.mark.asyncio
async def test_upload_document_stores_file(client, auth_headers, mock_minio):
    """Upload document → file được lưu vào MinIO."""
    # Tạo KB trước
    kb_resp = await client.post("/api/v1/knowledge-bases",
        json={"name": "Upload Test KB"}, headers=auth_headers)
    kb_id = kb_resp.json()["id"]

    # Upload file
    response = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files={"file": ("test.pdf", b"fake pdf content", "application/pdf")},
        headers=auth_headers,
    )
    assert response.status_code == 201
    # Verify MinIO put_object was called
    mock_minio.put_object.assert_called_once()
```

---

## 4. Redis Integration Tests (Cache/Queue)

### Chiến lược: Real Redis container hoặc fakeredis

#### Setup

```python
# tests/integration/conftest.py
import pytest
import redis.asyncio as aioredis

@pytest.fixture
async def redis_client():
    """Kết nối Redis test instance."""
    client = aioredis.from_url("redis://localhost:6380/1")  # DB 1 cho test
    yield client
    await client.flushdb()  # Xoá data test
    await client.aclose()
```

### Redis Test Patterns

```python
@pytest.mark.asyncio
async def test_rate_limit_enforced(client, auth_headers, redis_client):
    """Gửi quá nhiều requests → bị rate limit (429)."""
    # Gửi QUERY_RATE_PER_MINUTE + 1 requests
    for i in range(61):
        response = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
        if response.status_code == 429:
            break
    assert response.status_code == 429
```

---

## 5. External API Tests (Mock Strategy)

### Chiến lược: Mock outbound HTTP calls bằng respx

**Không bao giờ gọi external services thật trong tests.**

#### Dùng respx cho httpx-based external calls

```python
import respx
from httpx import Response

@pytest.mark.asyncio
@respx.mock
async def test_aiep_embedding_call(client, auth_headers):
    """Mock AIEP embedding API → verify request shape."""
    # Mock AIEP endpoint
    aiep_route = respx.post("https://aiep.example.com/v1/embeddings").mock(
        return_value=Response(200, json={
            "embeddings": [[0.1, 0.2, 0.3]],
            "model": "text-embedding-v1",
        })
    )

    # Trigger action that calls AIEP
    # ... (ví dụ: tạo document triggers embedding)

    # Verify request shape
    assert aiep_route.called
    request = aiep_route.calls[0].request
    assert "Authorization" in request.headers
```

#### Dùng unittest.mock cho non-httpx services

```python
from unittest.mock import patch, AsyncMock

@pytest.mark.asyncio
async def test_external_service_failure_handled(client, auth_headers):
    """External service fail → API trả về lỗi phù hợp, không crash."""
    with patch("app.services.some_service.call_external", new_callable=AsyncMock) as mock:
        mock.side_effect = ConnectionError("Service unavailable")
        response = await client.post("/api/v1/some-endpoint",
            json={...}, headers=auth_headers)
        assert response.status_code in (502, 503)
```

### Mock Patterns

**1. Success scenario** → Mock trả về response mong đợi
**2. Failure scenarios:**
- Network timeout → Mock raise `httpx.TimeoutException`
- 4xx errors → Mock trả về client error
- 5xx errors → Mock trả về server error
- Rate limiting → Mock trả về 429

**3. Request shape verification:**
- Assert đúng headers (API key, Content-Type)
- Assert đúng body structure
- Assert đúng URL và query params

### Lỗi hay gặp
- **Quên `@respx.mock` decorator** → gọi thật ra ngoài
- **Mock URL không chính xác** → request không bị intercept
- **Mock không cleanup** → ảnh hưởng test sau (respx auto-cleanup khi dùng decorator)

---

## 6. Celery Task Tests

### Chiến lược: Test task logic trực tiếp, không qua broker

```python
@pytest.mark.asyncio
async def test_ingestion_task_processes_document(db_session):
    """Test ingestion task xử lý document đúng."""
    from app.tasks.ingestion import process_document

    # Tạo test document trong DB
    # ...

    # Gọi task trực tiếp (không qua Celery broker)
    result = process_document(document_id=doc.id)

    # Verify: chunks được tạo, pipeline run được ghi lại
    assert result["status"] == "completed"
```

### Lỗi hay gặp
- **Task import kéo theo broker connection** → Mock broker trong conftest
- **Task cần DB session** → Inject test session

---

## 7. End-to-End (E2E) Flow Tests

### Chiến lược: Test complete user journey qua nhiều integration points

```python
# tests/integration/test_e2e_flow.py
import pytest
from faker import Faker

fake = Faker()

@pytest.mark.asyncio
async def test_full_user_journey(client):
    """E2E: Register → Login → Create KB → Upload Doc → List Docs → Delete → Trash → Restore."""
    email = fake.email()

    # Step 1: Register
    register_resp = await client.post("/api/v1/auth/register", json={
        "email": email, "password": "TestP@ss123", "full_name": "E2E User"
    })
    assert register_resp.status_code == 201
    user_id = register_resp.json()["id"]

    # Step 2: Login
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": email, "password": "TestP@ss123"
    })
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Step 3: Create Knowledge Base
    kb_resp = await client.post("/api/v1/knowledge-bases",
        json={"name": "E2E Test KB", "description": "Test"},
        headers=headers)
    assert kb_resp.status_code == 201
    kb_id = kb_resp.json()["id"]

    # Step 4: Upload Document
    upload_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files={"file": ("test.txt", b"Hello World", "text/plain")},
        headers=headers)
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()["id"]

    # Step 5: List Documents
    list_resp = await client.get(
        f"/api/v1/knowledge-bases/{kb_id}/documents", headers=headers)
    assert list_resp.status_code == 200
    assert len(list_resp.json()) >= 1

    # Step 6: Delete Document
    delete_resp = await client.delete(
        f"/api/v1/documents/{doc_id}", headers=headers)
    assert delete_resp.status_code in (200, 204)

    # Step 7: Check Trash
    trash_resp = await client.get(
        f"/api/v1/knowledge-bases/{kb_id}/trash", headers=headers)
    assert trash_resp.status_code == 200

    # Step 8: Restore from Trash
    restore_resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/trash/restore",
        json={"document_ids": [doc_id]},
        headers=headers)
    assert restore_resp.status_code == 200

    # Step 9: Health check
    health_resp = await client.get("/health")
    assert health_resp.status_code == 200
```

### E2E Lỗi hay gặp
- **Quá dài** → Chia thành smaller journeys (auth flow, KB flow, document flow)
- **Flaky** → Thêm retry và async wait, không dùng fixed sleep
- **Chậm** → Chỉ test critical paths
- **Khó debug** → Log mỗi step rõ ràng, fail message chỉ rõ step nào fail

---

## 8. Quản lý Test Data

### Factory Pattern (khuyến nghị)

```python
# tests/helpers/factories.py
from faker import Faker
from uuid import uuid4

fake = Faker()

def build_user(**overrides):
    """Tạo data user cho test — không lưu DB."""
    return {
        "email": fake.email(),
        "password": "TestP@ss123!",
        "full_name": fake.name(),
        **overrides,
    }

def build_knowledge_base(**overrides):
    """Tạo data KB cho test."""
    return {
        "name": f"Test KB {uuid4().hex[:8]}",
        "description": fake.sentence(),
        **overrides,
    }

def build_document_upload(filename="test.pdf", content=b"fake content"):
    """Tạo file upload cho test."""
    return {"file": (filename, content, "application/pdf")}
```

### Cleanup Strategies

**1. Transaction rollback** (nhanh nhất, khuyến nghị):
```
Bắt đầu transaction → Chạy test → Rollback
```

**2. Truncate tables** (đáng tin cậy):
```python
async def cleanup_tables(session):
    tables = ["audit_logs", "chunks", "uploaded_documents",
              "kb_permissions", "knowledge_bases", "user_roles", "users"]
    for table in tables:
        await session.execute(text(f'TRUNCATE TABLE "{table}" CASCADE'))
    await session.commit()
```

**3. Delete by test marker** (cần discipline):
```
Gắn tag cho test data → Delete by tag sau test
```
