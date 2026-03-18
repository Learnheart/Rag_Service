# Xử lý sự cố API E2E Testing — Hướng dẫn khắc phục

---

## 1. Docker Compose Startup Issues

### 1.1 Service không khởi động được

```
ERROR: for rag-postgres  Cannot start service postgres: driver failed ...
```

**Nguyên nhân:** Port đã bị chiếm hoặc Docker daemon chưa chạy.

**Khắc phục:**
```bash
# Kiểm tra port đang bị dùng
netstat -ano | findstr :5432
netstat -ano | findstr :6379
netstat -ano | findstr :9000

# Dừng tất cả containers cũ
docker compose down -v

# Xoá volumes cũ nếu cần
docker volume prune -f

# Khởi động lại
docker compose up -d --wait
```

### 1.2 PostgreSQL không healthy

```
rag-postgres  unhealthy
```

**Khắc phục:**
```bash
# Kiểm tra logs
docker compose logs postgres --tail 30

# Kiểm tra health check
docker exec rag-postgres pg_isready -U postgres

# Thường do: volume cũ bị corrupt → xoá volume
docker compose down -v
rm -rf docker-data/postgres
docker compose up -d --wait
```

### 1.3 MinIO không khởi động

```
Error: unable to initialize server
```

**Khắc phục:**
```bash
# Kiểm tra logs
docker compose logs minio --tail 20

# Xoá data cũ
docker compose down -v
rm -rf docker-data/minio
docker compose up -d --wait

# Verify MinIO sẵn sàng
curl -sf http://localhost:9000/minio/health/live && echo "OK" || echo "FAILED"
```

### 1.4 Redis connection refused

```
redis.exceptions.ConnectionError: Error 111 connecting to localhost:6379
```

**Khắc phục:**
```bash
# Verify Redis đang chạy
docker compose ps redis
docker compose logs redis --tail 10

# Test kết nối
docker exec rag-redis redis-cli ping
# Kết quả mong đợi: PONG
```

---

## 2. Service Health Check Failures

### 2.1 FastAPI server không phản hồi

```
httpx.ConnectError: All connection attempts failed
```

**Nguyên nhân thường gặp:**

| Nguyên nhân | Kiểm tra | Khắc phục |
|-------------|----------|-----------|
| Server chưa start | `curl http://localhost:8000/health` | `uvicorn app.main:app &` |
| Port sai | Kiểm tra `--port` flag | Đổi port hoặc env |
| Import error | Xem logs của uvicorn | Fix code errors |
| DB chưa migrate | Xem logs startup | `alembic upgrade head` |

**Debug:**
```bash
# Start server foreground để xem errors
uvicorn app.main:app --host 0.0.0.0 --port 8000

# Nếu bị import error, test import riêng
python -c "from app.main import app; print('OK')"
```

### 2.2 Health check timeout trong conftest

```
FAILED: API server không sẵn sàng tại http://localhost:8000 sau 60 giây
```

**Khắc phục:**
```bash
# 1. Verify services infrastructure
docker compose ps  # Tất cả phải healthy

# 2. Verify API server
curl -v http://localhost:8000/health

# 3. Kiểm tra database connection
python -c "
import asyncio
from app.database import engine
async def test():
    async with engine.begin() as conn:
        print('DB OK')
asyncio.run(test())
"

# 4. Tăng timeout nếu server chậm
export E2E_TIMEOUT=60
```

---

## 3. Database Migration Issues

### 3.1 Alembic migration failed

```
sqlalchemy.exc.ProgrammingError: relation "users" does not exist
```

**Khắc phục:**
```bash
# Chạy migrations
alembic upgrade head

# Nếu lỗi, reset DB
alembic downgrade base
alembic upgrade head

# Hoặc reset hoàn toàn
docker compose down -v
docker compose up -d --wait
alembic upgrade head
```

### 3.2 Database schema không khớp

```
sqlalchemy.exc.OperationalError: column "xxx" does not exist
```

**Khắc phục:**
```bash
# Kiểm tra migration history
alembic history --verbose

# Kiểm tra current revision
alembic current

# Tạo migration mới nếu có thay đổi model
alembic revision --autogenerate -m "update schema"
alembic upgrade head
```

### 3.3 Test dùng DB khác production

```bash
# Tạo DB riêng cho E2E
docker exec rag-postgres psql -U postgres -c "CREATE DATABASE rag_service_e2e;"

# Chạy migrations trên DB E2E
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service_e2e \
  alembic upgrade head

# Cấu hình test dùng DB E2E
export E2E_DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service_e2e
```

---

## 4. MinIO Connection Errors

### 4.1 Bucket không tồn tại

```
minio.error.S3Error: NoSuchBucket
```

**Khắc phục:**
```bash
# Tạo bucket qua mc CLI
docker exec rag-minio mc alias set local http://localhost:9000 minioadmin minioadmin
docker exec rag-minio mc mb local/rag-documents

# Hoặc qua MinIO Console: http://localhost:9001
# Login: minioadmin / minioadmin
```

### 4.2 Upload file thất bại

```
minio.error.S3Error: AccessDenied
```

**Khắc phục:**
```bash
# Kiểm tra credentials
echo "MINIO_ROOT_USER: minioadmin"
echo "MINIO_ROOT_PASSWORD: minioadmin"

# Verify kết nối
curl -s http://localhost:9000/minio/health/live
curl -s http://localhost:9001  # Console

# Kiểm tra bucket policy
docker exec rag-minio mc ls local/
```

---

## 5. Celery Worker Not Processing (tương lai)

### 5.1 Tasks không được pick up

```
# Document status stays "pending" forever
```

**Khắc phục:**
```bash
# Kiểm tra worker đang chạy
celery -A app.worker inspect active

# Kiểm tra queue
celery -A app.worker inspect reserved

# Kiểm tra Redis (broker)
docker exec rag-redis redis-cli KEYS "celery*"

# Start worker nếu chưa chạy
celery -A app.worker worker --loglevel=info &
```

### 5.2 Task failed silently

```bash
# Xem task results
celery -A app.worker inspect query_task <task_id>

# Xem worker logs
celery -A app.worker worker --loglevel=debug
```

---

## 6. Test Data Cleanup Failures

### 6.1 Orphaned test data

**Vấn đề:** Tests fail giữa chừng → data không được cleanup.

**Khắc phục:**
```python
# Dùng try/finally pattern
async def test_something(api_client, auth_headers):
    kb_id = None
    try:
        resp = await api_client.post("/api/v1/knowledge-bases", ...)
        kb_id = resp.json()["id"]
        # ... test logic ...
    finally:
        if kb_id:
            await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
```

**Hoặc dùng factory fixture:**
```python
# conftest.py — tự động cleanup
@pytest.fixture
async def create_kb(api_client, auth_headers):
    created = []
    async def _create(**kwargs):
        resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json=kwargs)
        kb = resp.json()
        created.append(kb["id"])
        return kb
    yield _create
    for kb_id in created:
        try:
            await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        except Exception:
            pass
```

### 6.2 Cleanup script cho E2E data

```bash
# Xoá tất cả data E2E (chạy thủ công khi cần)
docker exec rag-postgres psql -U postgres -d rag_service -c "
  DELETE FROM documents WHERE id IN (
    SELECT d.id FROM documents d
    JOIN knowledge_bases kb ON d.knowledge_base_id = kb.id
    JOIN users u ON kb.owner_id = u.id
    WHERE u.email LIKE 'e2e-%@test.com'
  );
  DELETE FROM knowledge_bases WHERE owner_id IN (
    SELECT id FROM users WHERE email LIKE 'e2e-%@test.com'
  );
  DELETE FROM users WHERE email LIKE 'e2e-%@test.com';
"
```

---

## 7. Async Timing Issues

### 7.1 Test timeout khi chờ worker

```
TimeoutError: Document xxx chưa xử lý xong sau 120 giây
```

**Khắc phục:**

```python
# 1. Tăng timeout
doc = await wait_for_doc_status(client, headers, kb_id, doc_id, timeout=300)

# 2. Kiểm tra worker có đang chạy
# Trong terminal: celery -A app.worker inspect active

# 3. Kiểm tra Redis broker
# docker exec rag-redis redis-cli KEYS "celery*"

# 4. Dùng exponential backoff
async def wait_with_backoff(check_fn, max_wait=120):
    delay = 1
    total = 0
    while total < max_wait:
        result = await check_fn()
        if result:
            return result
        await asyncio.sleep(delay)
        total += delay
        delay = min(delay * 1.5, 10)
    raise TimeoutError(f"Timeout sau {max_wait}s")
```

### 7.2 Race condition trong multi-user tests

```
# User B truy cập KB trước khi permission được grant
```

**Khắc phục:**
```python
# Verify permission đã được apply trước khi test
share_resp = await api_client.post(f"/api/v1/knowledge-bases/{kb_id}/permissions", ...)
assert share_resp.status_code in (200, 201)

# Chờ 1 chút nếu cần (eventually consistent)
await asyncio.sleep(0.5)

# Rồi mới test access
access_resp = await api_client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b)
```

### 7.3 Fixture scope mismatch

```
ScopeMismatch: You tried to access a function-scoped fixture from a session-scoped one
```

**Khắc phục:**
```python
# Session-scoped fixtures chỉ dùng session-scoped fixtures
@pytest.fixture(scope="session")
async def api_client():  # OK — không dùng function-scoped fixture
    async with httpx.AsyncClient(...) as client:
        yield client

# Function-scoped fixtures có thể dùng session-scoped
@pytest.fixture  # scope="function" (default)
async def create_kb(api_client, auth_headers):  # OK — dùng session-scoped fixtures
    ...
```

---

## 8. Common pytest Errors

### 8.1 Event loop already running

```
RuntimeError: This event loop is already running
```

**Khắc phục:**
```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

### 8.2 Fixture not found

```
ERRORS: fixture 'api_client' not found
```

**Khắc phục:**
```bash
# Kiểm tra conftest.py đúng vị trí
ls tests/e2e/conftest.py

# Kiểm tra __init__.py
ls tests/__init__.py
ls tests/e2e/__init__.py

# Chạy với verbose fixture info
pytest tests/e2e/ --fixtures
```

### 8.3 Async test không chạy

```
# Test function trả về coroutine thay vì chạy
```

**Khắc phục:**
```toml
# Đảm bảo asyncio_mode = "auto" trong pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"
```

```python
# Hoặc đánh dấu explicit
@pytest.mark.asyncio
async def test_something():
    ...
```

---

## 9. CI-Specific Issues

### 9.1 Tests pass local, fail trên CI

| Nguyên nhân | Kiểm tra | Khắc phục |
|-------------|----------|-----------|
| Service chưa ready | Health check logs | Tăng wait timeout |
| Port conflict | `netstat -tlnp` | Dùng random ports |
| Database chưa migrate | Alembic logs | Thêm migration step |
| Environment vars thiếu | `env | grep E2E` | Set trong CI config |
| Timeout quá ngắn | Test logs | Tăng `E2E_TIMEOUT` |

### 9.2 GitHub Actions services không connect

```yaml
# Đảm bảo dùng localhost (không phải container name)
env:
  DATABASE_URL: postgresql+asyncpg://postgres:postgres@localhost:5432/rag_service
  REDIS_URL: redis://localhost:6379/0
  E2E_BASE_URL: http://localhost:8000
```

---

## Quick Diagnostic Checklist

Khi E2E tests fail, chạy qua checklist này:

```bash
# 1. Docker services
docker compose ps
# Mong đợi: tất cả services "healthy" hoặc "running"

# 2. PostgreSQL
docker exec rag-postgres pg_isready -U postgres
# Mong đợi: "accepting connections"

# 3. Redis
docker exec rag-redis redis-cli ping
# Mong đợi: "PONG"

# 4. MinIO
curl -sf http://localhost:9000/minio/health/live && echo "OK"
# Mong đợi: "OK"

# 5. FastAPI
curl -sf http://localhost:8000/health | python -m json.tool
# Mong đợi: {"status": "healthy", ...}

# 6. Database migrations
alembic current
# Mong đợi: head revision

# 7. Test environment
echo "BASE_URL: ${E2E_BASE_URL:-http://localhost:8000}"
echo "TIMEOUT: ${E2E_TIMEOUT:-30}"
```
