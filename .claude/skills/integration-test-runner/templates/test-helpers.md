# Test Helpers — RAG Service QuickWin

Copy và điều chỉnh cho phù hợp. Tất cả helpers dành riêng cho Python/FastAPI/pytest.

---

## 1. Async Test Client Factory

```python
# tests/helpers/client.py
"""Factory tạo httpx AsyncClient cho integration tests."""
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.database import get_db


async def create_test_client(db_session=None):
    """Tạo test client — có thể inject DB session.

    Args:
        db_session: AsyncSession (optional) — nếu có, override get_db dependency.

    Returns:
        AsyncClient đã kết nối với FastAPI app qua ASGITransport.
    """
    if db_session is not None:
        async def override_get_db():
            yield db_session
        app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    client = AsyncClient(transport=transport, base_url="http://test")
    return client


async def cleanup_test_client(client):
    """Đóng client và cleanup dependency overrides."""
    await client.aclose()
    app.dependency_overrides.clear()
```

---

## 2. Auth Token Helper

```python
# tests/helpers/auth.py
"""Helper tạo JWT token cho test users."""
import jwt
from datetime import datetime, timedelta, timezone
from uuid import UUID

# Test-only secret — KHÔNG dùng cho production
TEST_JWT_SECRET = "test-secret-key-only-for-testing-min32chars"
TEST_JWT_ALGORITHM = "HS256"


def generate_test_token(
    user_id: str | UUID,
    email: str = "test@example.com",
    expires_in_minutes: int = 60,
) -> str:
    """Tạo JWT access token cho test user.

    Args:
        user_id: UUID của user.
        email: Email (optional, cho payload).
        expires_in_minutes: Thời gian hết hạn (phút).

    Returns:
        JWT token string.
    """
    payload = {
        "sub": str(user_id),
        "email": email,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=expires_in_minutes),
        "iat": datetime.now(timezone.utc),
        "type": "access",
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm=TEST_JWT_ALGORITHM)


def generate_expired_token(user_id: str | UUID) -> str:
    """Tạo token đã hết hạn — cho test unauthorized access."""
    payload = {
        "sub": str(user_id),
        "exp": datetime.now(timezone.utc) - timedelta(hours=1),
        "iat": datetime.now(timezone.utc) - timedelta(hours=2),
        "type": "access",
    }
    return jwt.encode(payload, TEST_JWT_SECRET, algorithm=TEST_JWT_ALGORITHM)


def generate_invalid_token() -> str:
    """Tạo token với secret sai — cho test invalid token."""
    payload = {
        "sub": "fake-user-id",
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
        "type": "access",
    }
    return jwt.encode(payload, "wrong-secret-key-this-is-not-valid", algorithm="HS256")


async def register_and_login(client, email=None, password="TestP@ss123!"):
    """Helper đăng ký + login → trả về (user_data, token, headers).

    Args:
        client: httpx AsyncClient fixture.
        email: Email tùy chọn (default: faker email).
        password: Password.

    Returns:
        Tuple (user_data, access_token, auth_headers).
    """
    from faker import Faker
    fake = Faker()

    if email is None:
        email = fake.email()

    # Register
    register_resp = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": fake.name(),
    })
    user_data = register_resp.json()

    # Login
    login_resp = await client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password,
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    return user_data, token, headers
```

---

## 3. Database Cleanup Helper

```python
# tests/helpers/db_cleanup.py
"""Helper xoá data test trong database."""
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


# Thứ tự tables — xoá FK dependencies trước
TABLE_CLEANUP_ORDER = [
    "audit_logs",
    "pipeline_runs",
    "retrieval_pipelines",
    "ingestion_pipelines",
    "chunks",
    "uploaded_documents",
    "kb_permissions",
    "knowledge_bases",
    "user_roles",
    "users",
    "roles",
]


async def truncate_all_tables(session: AsyncSession):
    """TRUNCATE tất cả tables — dùng giữa test groups.

    Args:
        session: AsyncSession đã kết nối test database.
    """
    for table in TABLE_CLEANUP_ORDER:
        try:
            await session.execute(text(f'TRUNCATE TABLE "{table}" CASCADE'))
        except Exception:
            pass  # Table chưa tồn tại — OK
    await session.commit()


async def truncate_tables(session: AsyncSession, *table_names: str):
    """TRUNCATE các tables cụ thể.

    Args:
        session: AsyncSession.
        table_names: Tên tables cần truncate.
    """
    for table in table_names:
        await session.execute(text(f'TRUNCATE TABLE "{table}" CASCADE'))
    await session.commit()


async def count_rows(session: AsyncSession, table_name: str) -> int:
    """Đếm số rows trong 1 table — dùng cho assertions.

    Args:
        session: AsyncSession.
        table_name: Tên table.

    Returns:
        Số rows.
    """
    result = await session.execute(text(f'SELECT COUNT(*) FROM "{table_name}"'))
    return result.scalar()
```

---

## 4. Test Data Factory

```python
# tests/helpers/factories.py
"""Factory functions tạo test data cho RAG Service."""
from faker import Faker
from uuid import uuid4

fake = Faker()


# ─── User ───

def build_user(**overrides) -> dict:
    """Tạo data user — chưa lưu DB, dùng cho API requests.

    Args:
        **overrides: Override bất kỳ field nào.

    Returns:
        Dict chứa user data.
    """
    return {
        "email": fake.unique.email(),
        "password": "TestP@ss123!",
        "full_name": fake.name(),
        **overrides,
    }


def build_users(count: int, **overrides) -> list[dict]:
    """Tạo nhiều users cùng lúc."""
    return [build_user(**overrides) for _ in range(count)]


# ─── Knowledge Base ───

def build_knowledge_base(**overrides) -> dict:
    """Tạo data KB — dùng cho API requests.

    Args:
        **overrides: Override bất kỳ field nào.

    Returns:
        Dict chứa KB data.
    """
    return {
        "name": f"Test KB {uuid4().hex[:8]}",
        "description": fake.sentence(),
        **overrides,
    }


# ─── Document Upload ───

def build_document_upload(
    filename: str = "test_document.pdf",
    content: bytes = b"Fake PDF content for testing",
    content_type: str = "application/pdf",
) -> dict:
    """Tạo file upload data — dùng cho multipart upload requests.

    Args:
        filename: Tên file.
        content: Nội dung file (bytes).
        content_type: MIME type.

    Returns:
        Dict dùng cho httpx files= parameter.
    """
    return {"file": (filename, content, content_type)}


def build_text_document(
    filename: str = "test.txt",
    content: str = "This is test content for RAG processing.",
) -> dict:
    """Tạo text document upload."""
    return {"file": (filename, content.encode("utf-8"), "text/plain")}


def build_large_document(size_mb: int = 1) -> dict:
    """Tạo document lớn — dùng test quota limits.

    Args:
        size_mb: Kích thước file (MB).

    Returns:
        Dict chứa file upload data.
    """
    content = b"X" * (size_mb * 1024 * 1024)
    return {"file": (f"large_{size_mb}mb.pdf", content, "application/pdf")}


# ─── Model-level factories (dùng khi cần insert trực tiếp vào DB) ───

def build_user_model(**overrides) -> dict:
    """Data cho User model — dùng khi insert trực tiếp qua SQLAlchemy.

    Lưu ý: password cần được hash trước khi lưu.
    """
    return {
        "email": fake.unique.email(),
        "hashed_password": "$2b$12$test_hash_placeholder",
        "full_name": fake.name(),
        "is_active": True,
        **overrides,
    }


def build_kb_model(owner_id: str, **overrides) -> dict:
    """Data cho KnowledgeBase model."""
    return {
        "name": f"Test KB {uuid4().hex[:8]}",
        "description": fake.sentence(),
        "owner_id": owner_id,
        **overrides,
    }


def build_document_model(kb_id: str, uploaded_by: str, **overrides) -> dict:
    """Data cho UploadedDocument model."""
    return {
        "knowledge_base_id": kb_id,
        "uploaded_by": uploaded_by,
        "original_filename": f"test_{uuid4().hex[:8]}.pdf",
        "file_size": fake.random_int(min=1000, max=5000000),
        "mime_type": "application/pdf",
        "storage_path": f"test/{uuid4().hex}.pdf",
        **overrides,
    }
```

---

## 5. MinIO Test Helper

```python
# tests/helpers/minio_helper.py
"""Helper cho MinIO operations trong tests."""
from unittest.mock import MagicMock, patch
from io import BytesIO


class MockMinioClient:
    """Mock MinIO client — không cần container thật.

    Sử dụng:
        @pytest.fixture
        def mock_minio():
            with MockMinioClient.patch() as mock:
                yield mock
    """

    def __init__(self):
        self._objects: dict[str, bytes] = {}
        self._buckets: set[str] = {"test-rag-storage"}

    def put_object(self, bucket_name, object_name, data, length=None, **kwargs):
        """Mock upload file."""
        if hasattr(data, 'read'):
            self._objects[f"{bucket_name}/{object_name}"] = data.read()
        else:
            self._objects[f"{bucket_name}/{object_name}"] = data
        return None

    def get_object(self, bucket_name, object_name):
        """Mock download file."""
        key = f"{bucket_name}/{object_name}"
        if key not in self._objects:
            raise Exception(f"Object not found: {key}")
        response = MagicMock()
        response.read.return_value = self._objects[key]
        response.data = self._objects[key]
        return response

    def remove_object(self, bucket_name, object_name):
        """Mock xoá file."""
        key = f"{bucket_name}/{object_name}"
        self._objects.pop(key, None)

    def bucket_exists(self, bucket_name):
        """Mock kiểm tra bucket."""
        return bucket_name in self._buckets

    def make_bucket(self, bucket_name):
        """Mock tạo bucket."""
        self._buckets.add(bucket_name)

    def list_objects(self, bucket_name, prefix="", recursive=False):
        """Mock liệt kê objects."""
        result = []
        for key in self._objects:
            if key.startswith(f"{bucket_name}/{prefix}"):
                obj = MagicMock()
                obj.object_name = key.split("/", 1)[1]
                obj.size = len(self._objects[key])
                result.append(obj)
        return result

    @classmethod
    def patch(cls, target="app.services.minio_client.minio_client"):
        """Context manager để patch MinIO client.

        Args:
            target: Import path của minio client trong app.

        Usage:
            with MockMinioClient.patch() as mock:
                # mock là MockMinioClient instance
                response = await client.post("/upload", ...)
                assert len(mock._objects) == 1
        """
        mock = cls()
        return patch(target, mock)
```

---

## 6. Wait-For Helper (Async Polling)

```python
# tests/helpers/wait_for.py
"""Helper chờ async operations hoàn thành — dùng cho eventual consistency."""
import asyncio
from typing import Callable, Awaitable, TypeVar

T = TypeVar("T")


async def wait_for(
    assertion: Callable[[], Awaitable[None]],
    timeout: float = 5.0,
    interval: float = 0.2,
    message: str = "Chờ assertion vượt quá timeout",
) -> None:
    """Chờ cho đến khi assertion pass hoặc timeout.

    Hữu ích khi test async operations như:
    - Celery task hoàn thành
    - Database eventual consistency
    - Redis cache update

    Args:
        assertion: Async function chứa assertions — raise nếu chưa đúng.
        timeout: Thời gian chờ tối đa (giây).
        interval: Khoảng cách giữa các lần thử (giây).
        message: Message khi timeout.

    Raises:
        TimeoutError nếu assertion không pass trong thời gian cho phép.

    Usage:
        await wait_for(lambda: check_task_completed(task_id), timeout=10)
    """
    import time
    start = time.time()
    last_error = None

    while time.time() - start < timeout:
        try:
            await assertion()
            return
        except (AssertionError, Exception) as e:
            last_error = e
            await asyncio.sleep(interval)

    raise TimeoutError(f"{message} ({timeout}s): {last_error}")


async def wait_for_value(
    getter: Callable[[], Awaitable[T]],
    expected: T,
    timeout: float = 5.0,
    interval: float = 0.2,
    message: str = "Giá trị không đạt mong đợi trong timeout",
) -> T:
    """Chờ cho đến khi getter trả về giá trị mong đợi.

    Args:
        getter: Async function trả về giá trị cần kiểm tra.
        expected: Giá trị mong đợi.
        timeout: Thời gian chờ tối đa (giây).
        interval: Khoảng cách giữa các lần thử (giây).
        message: Message khi timeout.

    Returns:
        Giá trị cuối cùng nếu match.

    Usage:
        status = await wait_for_value(
            lambda: get_pipeline_status(run_id),
            expected="completed",
            timeout=30,
        )
    """
    import time
    start = time.time()
    last_value = None

    while time.time() - start < timeout:
        last_value = await getter()
        if last_value == expected:
            return last_value
        await asyncio.sleep(interval)

    raise TimeoutError(
        f"{message}: expected={expected}, got={last_value} ({timeout}s)"
    )
```

---

## 7. Pytest Fixture Patterns

```python
# tests/conftest.py — Tổng hợp fixture patterns

import os
import pytest
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from httpx import AsyncClient, ASGITransport

# ─── Environment setup (chạy trước khi import app) ───
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5433/rag_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6380/1")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-only-for-testing-min32chars")

from app.main import app
from app.database import get_db
from app.models.base import Base


# ─── Session-scoped: chạy 1 lần cho cả test session ───

@pytest.fixture(scope="session")
async def test_engine():
    """Engine kết nối test DB — tạo schema khi start."""
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


# ─── Function-scoped: mỗi test 1 instance riêng ───

@pytest.fixture
async def db_session(test_engine):
    """DB session với auto-rollback — test data tự cleanup."""
    session_factory = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)
    async with session_factory() as session:
        async with session.begin():
            yield session
            await session.rollback()


@pytest.fixture
async def client(db_session):
    """httpx AsyncClient — inject test DB session."""
    async def override_get_db():
        yield db_session
    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture
async def auth_headers(client):
    """Auth headers — tạo user + login tự động."""
    from tests.helpers.auth import register_and_login
    _, _, headers = await register_and_login(client)
    return headers


@pytest.fixture
async def second_user_headers(client):
    """Auth headers cho user thứ 2 — access control tests."""
    from tests.helpers.auth import register_and_login
    _, _, headers = await register_and_login(client)
    return headers


@pytest.fixture
async def kb_id(client, auth_headers):
    """KB ID đã tạo sẵn — tiết kiệm setup."""
    from tests.helpers.factories import build_knowledge_base
    resp = await client.post(
        "/api/v1/knowledge-bases",
        json=build_knowledge_base(),
        headers=auth_headers,
    )
    return resp.json()["id"]
```

---

## 8. Environment Check Helper

```python
# tests/helpers/env_check.py
"""Kiểm tra infrastructure trước khi chạy tests — fail fast nếu chưa sẵn sàng."""
import asyncio
import sys


async def check_postgres(url: str) -> bool:
    """Kiểm tra PostgreSQL kết nối được."""
    try:
        from sqlalchemy.ext.asyncio import create_async_engine
        engine = create_async_engine(url)
        async with engine.connect() as conn:
            await conn.execute("SELECT 1")
        await engine.dispose()
        return True
    except Exception as e:
        print(f"PostgreSQL check failed: {e}")
        return False


async def check_redis(url: str) -> bool:
    """Kiểm tra Redis kết nối được."""
    try:
        import redis.asyncio as aioredis
        client = aioredis.from_url(url)
        await client.ping()
        await client.aclose()
        return True
    except Exception as e:
        print(f"Redis check failed: {e}")
        return False


async def check_minio(endpoint: str, access_key: str, secret_key: str) -> bool:
    """Kiểm tra MinIO kết nối được."""
    try:
        from minio import Minio
        client = Minio(endpoint, access_key=access_key,
                       secret_key=secret_key, secure=False)
        client.list_buckets()
        return True
    except Exception as e:
        print(f"MinIO check failed: {e}")
        return False


async def preflight_check():
    """Chạy tất cả checks — in kết quả + exit nếu fail."""
    import os

    results = {}

    # PostgreSQL
    db_url = os.environ.get("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5433/rag_test")
    results["PostgreSQL"] = await check_postgres(db_url)

    # Redis (optional)
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6380/1")
    results["Redis"] = await check_redis(redis_url)

    # MinIO (optional)
    minio_endpoint = os.environ.get("MINIO_ENDPOINT", "localhost:9002")
    minio_access = os.environ.get("MINIO_ACCESS_KEY", "minioadmin")
    minio_secret = os.environ.get("MINIO_SECRET_KEY", "minioadmin")
    results["MinIO"] = await check_minio(minio_endpoint, minio_access, minio_secret)

    # Report
    print("\n=== Preflight Check ===")
    all_ok = True
    for service, ok in results.items():
        status = "OK" if ok else "FAIL"
        print(f"  {service}: {status}")
        if not ok:
            all_ok = False

    if not all_ok:
        print("\nMot so services khong san sang.")
        print("Chay: docker compose -f docker-compose.test.yml up -d --wait")
        sys.exit(1)

    print("\nTat ca services san sang. Chay tests...\n")


if __name__ == "__main__":
    asyncio.run(preflight_check())
```

---

## 9. Assertion Helpers

```python
# tests/helpers/assertions.py
"""Custom assertion helpers cho RAG Service tests."""
from datetime import datetime


def assert_api_success(response, expected_status=200):
    """Assert API response thành công + trả về data.

    Args:
        response: httpx Response.
        expected_status: Status code mong đợi.

    Returns:
        response.json() nếu thành công.
    """
    assert response.status_code == expected_status, (
        f"Expected {expected_status}, got {response.status_code}. "
        f"Body: {response.text[:500]}"
    )
    return response.json()


def assert_api_error(response, expected_status, error_substring=None):
    """Assert API response lỗi + message phù hợp.

    Args:
        response: httpx Response.
        expected_status: Status code mong đợi (4xx/5xx).
        error_substring: Substring phải có trong error message.
    """
    assert response.status_code == expected_status, (
        f"Expected {expected_status}, got {response.status_code}. "
        f"Body: {response.text[:500]}"
    )
    if error_substring:
        body = response.text.lower()
        assert error_substring.lower() in body, (
            f"Expected '{error_substring}' in response, got: {response.text[:500]}"
        )


def assert_has_fields(data: dict, *fields: str):
    """Assert dict chứa tất cả fields yêu cầu.

    Args:
        data: Dict cần kiểm tra.
        fields: Tên các fields bắt buộc.
    """
    missing = [f for f in fields if f not in data]
    assert not missing, f"Missing fields: {missing}. Available: {list(data.keys())}"


def assert_iso_datetime(value: str):
    """Assert value là ISO datetime string hợp lệ."""
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise AssertionError(f"Not a valid ISO datetime: {value}")
```
