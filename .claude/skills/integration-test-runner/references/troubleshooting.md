# Xử lý sự cố — Lỗi thường gặp khi chạy Integration Tests

Khi tests fail, tham khảo file này để diagnose nhanh.
Tất cả lỗi liên quan đến Python/FastAPI/pytest + PostgreSQL/MinIO/Redis.

---

## 1. Lỗi kết nối Database (asyncpg + PostgreSQL)

### 1.1 asyncpg connection refused

```
asyncpg.exceptions.ConnectionDoesNotExistError: connection refused
sqlalchemy.exc.OperationalError: (sqlalchemy.dialects.postgresql.asyncpg) ...
ConnectionRefusedError: [Errno 111] Connect call failed ('127.0.0.1', 5433)
```

**Nguyên nhân**: PostgreSQL container chưa start hoặc port sai.
**Cách sửa**:
```bash
# Kiểm tra container đang chạy
docker ps | grep postgres

# Kiểm tra port (test dùng 5433, dev dùng 5432)
docker compose -f docker-compose.test.yml ps

# Nếu chưa start
docker compose -f docker-compose.test.yml up -d test-postgres

# Chờ ready
docker compose -f docker-compose.test.yml exec test-postgres pg_isready -U test
```

### 1.2 Database không tồn tại

```
asyncpg.exceptions.InvalidCatalogNameError: database "rag_test" does not exist
```

**Cách sửa**:
```bash
# Tạo database thủ công
docker compose -f docker-compose.test.yml exec test-postgres \
  psql -U test -c "CREATE DATABASE rag_test;"

# Hoặc kiểm tra docker-compose.test.yml có POSTGRES_DB=rag_test
```

### 1.3 Schema/Table không tồn tại

```
asyncpg.exceptions.UndefinedTableError: relation "users" does not exist
sqlalchemy.exc.ProgrammingError: relation "knowledge_bases" does not exist
```

**Nguyên nhân**: Chưa chạy migration hoặc `Base.metadata.create_all()`.
**Cách sửa**:
```bash
# Cách 1: Chạy Alembic migrations
DATABASE_URL=postgresql+asyncpg://test:test@localhost:5433/rag_test \
  alembic upgrade head

# Cách 2: Kiểm tra fixture test_engine có create_all
# Trong tests/conftest.py:
@pytest.fixture(scope="session")
async def test_engine():
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)  # <-- Phải có dòng này
    yield engine
```

### 1.4 Connection pool exhausted

```
asyncpg.exceptions.TooManyConnectionsError: too many connections for role "test"
sqlalchemy.exc.TimeoutError: QueuePool limit of size X overflow Y reached
```

**Cách sửa**:
```python
# Giảm pool size trong test engine
engine = create_async_engine(
    TEST_DATABASE_URL,
    pool_size=5,
    max_overflow=2,
)

# Hoặc đảm bảo sessions được close đúng cách trong fixtures
```

---

## 2. Lỗi SQLAlchemy Session trong Tests

### 2.1 Session đã đóng

```
sqlalchemy.exc.InvalidRequestError: This Session's transaction has been rolled back
sqlalchemy.orm.exc.DetachedInstanceError: Instance <User> is not bound to a Session
```

**Nguyên nhân**: Session bị close/rollback trước khi truy cập lazy-loaded attributes.
**Cách sửa**:
```python
# Cách 1: Dùng expire_on_commit=False
async_session = async_sessionmaker(engine, expire_on_commit=False)

# Cách 2: Eager load relationships
from sqlalchemy.orm import selectinload
result = await session.execute(
    select(User).options(selectinload(User.knowledge_bases))
)

# Cách 3: Refresh object sau commit
await session.refresh(user)
```

### 2.2 Nested transaction không được hỗ trợ

```
sqlalchemy.exc.InvalidRequestError: A transaction is already begun on this Session
```

**Cách sửa**:
```python
# Đảm bảo fixture dùng begin() đúng cách
@pytest.fixture
async def db_session(test_engine):
    async_session = async_sessionmaker(test_engine, expire_on_commit=False)
    async with async_session() as session:
        # KHÔNG nested begin() nếu đã trong transaction
        yield session
        await session.rollback()
```

### 2.3 Unique constraint violation giữa tests

```
asyncpg.exceptions.UniqueViolationError: duplicate key value violates unique constraint "users_email_key"
sqlalchemy.exc.IntegrityError: (asyncpg.UniqueViolationError)
```

**Nguyên nhân**: Test data từ test trước không cleanup.
**Cách sửa**:
```python
# Cách 1: Transaction rollback (khuyến nghị)
@pytest.fixture
async def db_session(test_engine):
    async with async_session() as session:
        async with session.begin():
            yield session
            await session.rollback()  # Auto cleanup

# Cách 2: Dùng unique data
from faker import Faker
fake = Faker()
email = fake.unique.email()

# Cách 3: Truncate tables
from sqlalchemy import text
await session.execute(text('TRUNCATE TABLE "users" CASCADE'))
```

---

## 3. Lỗi pytest-asyncio

### 3.1 Event loop đã đóng

```
RuntimeError: Event loop is closed
RuntimeError: Cannot run the event loop while another loop is running
```

**Cách sửa**:
```toml
# pyproject.toml — đặt asyncio_mode
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

```python
# Nếu dùng session-scoped async fixtures
@pytest.fixture(scope="session")
def event_loop():
    """Tạo event loop dùng chung cho cả session."""
    import asyncio
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()
```

### 3.2 Fixture scope mismatch

```
ScopeMismatch: You tried to access the function scoped fixture 'db_session'
with a session scoped request object
```

**Nguyên nhân**: Session-scoped fixture gọi function-scoped fixture.
**Cách sửa**:
```python
# engine = session scope
# db_session = function scope (mỗi test 1 session riêng)
# client = function scope (dùng db_session)

# KHÔNG làm:
# @pytest.fixture(scope="session")
# async def something(db_session):  # db_session là function scope!
```

### 3.3 Async fixture không được chờ

```
TypeError: object async_generator can't be used in 'await' expression
RuntimeWarning: coroutine was never awaited
```

**Cách sửa**:
```python
# Đảm bảo dùng async def + yield cho async fixtures
@pytest.fixture
async def client():  # PHẢI có async
    async with AsyncClient(...) as ac:
        yield ac  # yield, không return

# Và test function phải có @pytest.mark.asyncio hoặc asyncio_mode="auto"
```

---

## 4. Lỗi httpx AsyncClient

### 4.1 Transport error

```
httpx.UnsupportedProtocol: Request URL is missing an 'http://' or 'https://' protocol
httpx.ConnectError: [Errno 111] Connection refused
```

**Cách sửa**:
```python
# Đảm bảo dùng ASGITransport + base_url
from httpx import AsyncClient, ASGITransport
from app.main import app

transport = ASGITransport(app=app)
async with AsyncClient(transport=transport, base_url="http://test") as ac:
    response = await ac.get("/health")
    # base_url="http://test" — bắt buộc phải có scheme
```

### 4.2 Dependency override không hoạt động

```
# Response trả về data từ production DB thay vì test DB
```

**Cách sửa**:
```python
# Override TRƯỚC khi tạo client, clear SAU khi dùng
@pytest.fixture
async def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session  # Override
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()  # Cleanup

# Nếu get_db là async generator:
async def override_get_db():
    yield db_session
app.dependency_overrides[get_db] = override_get_db
```

### 4.3 File upload test không hoạt động

```
422 Unprocessable Entity: field required (file)
```

**Cách sửa**:
```python
# Dùng files= parameter, KHÔNG dùng json=
response = await client.post(
    f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
    files={"file": ("test.pdf", b"content", "application/pdf")},
    headers=auth_headers,
)
# Lưu ý: KHÔNG set Content-Type header khi upload file — httpx tự set
```

---

## 5. Lỗi MinIO

### 5.1 MinIO connection refused

```
minio.error.ServerError: Connection refused
urllib3.exceptions.MaxRetryError: Max retries exceeded with url
```

**Cách sửa**:
```bash
# Kiểm tra MinIO container
docker ps | grep minio

# Start MinIO test container
docker compose -f docker-compose.test.yml up -d test-minio

# Kiểm tra endpoint đúng (test dùng port 9002)
# .env.test: MINIO_ENDPOINT=localhost:9002
```

### 5.2 Bucket không tồn tại

```
minio.error.S3Error: The specified bucket does not exist
```

**Cách sửa**:
```python
# Tạo bucket trong fixture
@pytest.fixture(scope="session")
def minio_client():
    client = Minio("localhost:9002", access_key="minioadmin",
                    secret_key="minioadmin", secure=False)
    bucket = "test-rag-storage"
    if not client.bucket_exists(bucket):
        client.make_bucket(bucket)
    yield client
```

### 5.3 Mock MinIO thay vì kết nối thật

```python
# Khi không có MinIO container
from unittest.mock import patch, MagicMock

@pytest.fixture
def mock_minio():
    with patch("app.services.minio_client.get_minio_client") as mock:
        client = MagicMock()
        client.put_object.return_value = None
        client.bucket_exists.return_value = True
        mock.return_value = client
        yield client
```

---

## 6. Lỗi Redis

### 6.1 Redis connection refused

```
redis.exceptions.ConnectionError: Error 111 connecting to localhost:6380
```

**Cách sửa**:
```bash
# Start Redis test container
docker compose -f docker-compose.test.yml up -d test-redis

# Kiểm tra port (test dùng 6380)
docker compose -f docker-compose.test.yml ps
```

### 6.2 Redis data từ test trước

```
# Rate limit test fail vì counter đã tồn tại
```

**Cách sửa**:
```python
@pytest.fixture
async def redis_client():
    import redis.asyncio as aioredis
    client = aioredis.from_url("redis://localhost:6380/1")
    yield client
    await client.flushdb()  # Xoá hết data sau mỗi test
    await client.aclose()
```

---

## 7. Lỗi Alembic Migration

### 7.1 Migration không đồng bộ với models

```
sqlalchemy.exc.ProgrammingError: column "new_column" of relation "users" does not exist
```

**Cách sửa**:
```bash
# Tạo migration mới
alembic revision --autogenerate -m "sync with models"

# Chạy migration trên test DB
DATABASE_URL=postgresql+asyncpg://test:test@localhost:5433/rag_test \
  alembic upgrade head

# Hoặc trong test: dùng create_all() thay vì migrations
# (nhanh hơn, nhưng không test migration logic)
```

### 7.2 Migration target không tồn tại

```
alembic.util.exc.CommandError: Can't locate revision identified by 'abc123'
```

**Cách sửa**:
```bash
# Reset migration state trên test DB
alembic downgrade base
alembic upgrade head

# Hoặc drop test DB và tạo lại
docker compose -f docker-compose.test.yml exec test-postgres \
  psql -U test -c "DROP DATABASE rag_test; CREATE DATABASE rag_test;"
```

---

## 8. Lỗi phổ biến khác

### 8.1 Import error khi chạy tests

```
ModuleNotFoundError: No module named 'app'
ImportError: cannot import name 'app' from 'app.main'
```

**Cách sửa**:
```bash
# Cài project ở chế độ editable
pip install -e ".[dev]"

# Hoặc thêm vào conftest.py
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))
```

### 8.2 Python version không đúng

```
SyntaxError: f-string: unmatched '('  # Python < 3.12
TypeError: X | Y syntax requires Python 3.10+
```

**Cách sửa**:
```bash
# Kiểm tra version
python --version  # Cần >= 3.12

# Dùng pyenv
pyenv install 3.12
pyenv local 3.12
```

### 8.3 Missing environment variables

```
pydantic_settings.errors.SettingsError: error for DATABASE_URL: field required
ValidationError: JWT_SECRET_KEY field required
```

**Cách sửa**:
```bash
# Kiểm tra .env.test tồn tại
ls -la .env.test

# Load env trước khi chạy tests
# Cách 1: Trong conftest.py
import os
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5433/rag_test")

# Cách 2: Command line
env $(cat .env.test | xargs) pytest tests/integration/ -v

# Cách 3: Dùng python-dotenv trong conftest
from dotenv import load_dotenv
load_dotenv(".env.test")
```

### 8.4 Test timeout

```
asyncio.exceptions.TimeoutError
pytest: timeout exceeded (30s)
```

**Cách sửa**:
```python
# Tăng timeout trong pyproject.toml
[tool.pytest.ini_options]
timeout = 60

# Hoặc per-test
@pytest.mark.timeout(60)
async def test_slow_operation():
    ...

# Kiểm tra xem operation có thực sự chậm hay bị deadlock
```

---

## 9. Flaky Test Patterns

### Nguyên nhân và cách sửa phổ biến:

| Pattern | Triệu chứng | Cách sửa |
|---------|-------------|----------|
| Shared DB state | Test pass riêng, fail trong suite | Transaction rollback mỗi test |
| Time-dependent | Fail gần nửa đêm/timezone | Dùng `freezegun` hoặc mock time |
| Race condition | Pass/fail ngẫu nhiên | Thêm `await asyncio.sleep()` hoặc retry |
| Order-dependent | Pass riêng, fail khi chạy cùng | Đảm bảo setup/teardown đúng |
| Resource leak | Fail sau nhiều tests | Close sessions, connections đúng |
| Event loop conflict | Fail sporadic | Dùng `asyncio_mode = "auto"` |

### Chiến lược chống flaky:
```
1. Mỗi test tự tạo và cleanup data riêng (transaction rollback)
2. Không rely on insertion order hoặc auto-increment IDs
3. Dùng faker cho unique test data
4. Chạy tests sequential cho integration tests (-p no:xdist)
5. Đặt timeout đủ lớn cho async operations
6. Dùng retry cho infrastructure-dependent assertions
```
