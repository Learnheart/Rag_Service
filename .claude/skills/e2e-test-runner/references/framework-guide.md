# Hướng dẫn API E2E Testing — Khi nào dùng và cách triển khai

---

## Phân biệt API E2E Test vs Integration Test

### Khi nào dùng API E2E Test?

| Tình huống | Dùng E2E | Dùng Integration |
|------------|----------|-----------------|
| Test user journey hoàn chỉnh (register → query) | X | |
| Test 1 service + DB | | X |
| Test pipeline xuyên suốt (upload → ingest → query) | X | |
| Test 1 API endpoint cụ thể | | X |
| Test hệ thống với tất cả services thật | X | |
| Test logic business với mock external | | X |
| Smoke test trước deploy | X | |
| Test mỗi khi commit code | | X |

### So sánh chi tiết

```
                    Integration Test              E2E Test (API-level)
                    ─────────────────             ────────────────────
Services:           1-2 services thật             Tất cả services thật
                    Mock phần còn lại             Không mock gì cả

Database:           Test DB, rollback             Real DB, cleanup qua API
                    sau mỗi test                  sau mỗi test

External:           Mock MinIO, Redis,            Real MinIO, Redis,
                    Milvus, ES                    Milvus, ES

Speed:              Nhanh (< 1 giây/test)         Chậm hơn (2-30 giây/test)

Chạy khi:           Mỗi commit                    Pre-deploy, CI nightly

Setup:              pytest + TestClient            pytest + httpx + Docker Compose
                    (in-process)                   (real running services)

Fail nghĩa là:     Component X bị lỗi             User journey Y bị gãy
```

---

## Full Stack Setup với Docker Compose

### Khởi động hệ thống cho E2E

```bash
# Bước 1: Start infrastructure (PostgreSQL, Redis, MinIO)
docker compose up -d --wait

# Bước 2: Chạy database migrations
alembic upgrade head

# Bước 3: Start FastAPI server
uvicorn app.main:app --host 0.0.0.0 --port 8000 &

# Bước 4: Verify tất cả sẵn sàng
curl -sf http://localhost:8000/health && echo "API OK"
docker compose ps  # Tất cả services healthy
```

### Tương lai — khi có thêm services

```bash
# Dùng file compose mở rộng
docker compose -f docker-compose.yml -f docker-compose.e2e.yml up -d --wait

# Start Celery worker
celery -A app.worker worker --loglevel=info &

# Verify Milvus
curl -sf http://localhost:9091/healthz && echo "Milvus OK"

# Verify Elasticsearch
curl -sf http://localhost:9200/_cluster/health && echo "ES OK"
```

---

## Chiến lược Test Isolation cho E2E

### Nguyên tắc: Mỗi test tự chứa

```python
# ĐÚNG — tự tạo data, tự cleanup
async def test_kb_crud(api_client, auth_headers):
    # Tạo KB
    resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
        "name": f"Test KB {uuid.uuid4().hex[:6]}",
        "description": "Test"
    })
    kb_id = resp.json()["id"]

    try:
        # ... test logic ...
        pass
    finally:
        # Cleanup
        await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)


# SAI — phụ thuộc data từ test khác
async def test_list_kb(api_client, auth_headers):
    # Assume KB đã tồn tại từ test trước → FRAGILE!
    resp = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
    assert len(resp.json()["items"]) > 0  # Có thể fail nếu chạy riêng
```

### Factory Fixture Pattern

```python
@pytest.fixture
async def create_kb(api_client, auth_headers):
    """Factory fixture — tạo KB và tự cleanup."""
    created = []

    async def _create(**kwargs):
        data = {
            "name": kwargs.get("name", f"E2E KB {uuid.uuid4().hex[:6]}"),
            "description": kwargs.get("description", "E2E test KB"),
        }
        resp = await api_client.post(
            "/api/v1/knowledge-bases", headers=auth_headers, json=data
        )
        assert resp.status_code == 201
        kb = resp.json()
        created.append(kb["id"])
        return kb

    yield _create

    for kb_id in created:
        try:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
        except Exception:
            pass
```

### Unique Data cho mỗi test

```python
# Dùng uuid để tránh conflict giữa các test chạy song song
unique = uuid.uuid4().hex[:8]
email = f"e2e-{unique}@test.com"
kb_name = f"E2E KB {unique}"
```

---

## Quản lý Test Data

### Seed qua API (khuyến nghị)

```python
@pytest.fixture(scope="session")
async def seeded_kb(api_client, auth_headers):
    """Tạo KB với documents sẵn sàng cho query tests."""
    # Tạo KB
    kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
        "name": f"Seeded KB {uuid.uuid4().hex[:6]}",
        "description": "KB được seed sẵn cho E2E tests",
    })
    kb_id = kb_resp.json()["id"]

    # Upload documents
    for i, content in enumerate(["AI overview doc", "ML basics doc", "NLP intro doc"]):
        files = {"file": (f"doc-{i}.txt", io.BytesIO(content.encode()), "text/plain")}
        await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
            files=files,
        )

    yield kb_id

    # Cleanup
    await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
```

### Cleanup sau mỗi test

```python
@pytest.fixture(autouse=True)
async def cleanup_test_data(api_client, auth_headers):
    """Automatic cleanup: ghi nhận state trước test, xóa data mới sau test."""
    # Ghi nhận KBs hiện có trước test
    before = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
    existing_ids = {kb["id"] for kb in before.json().get("items", [])}

    yield

    # Xóa KBs mới tạo trong test
    after = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
    for kb in after.json().get("items", []):
        if kb["id"] not in existing_ids:
            try:
                await api_client.delete(
                    f"/api/v1/knowledge-bases/{kb['id']}", headers=auth_headers
                )
            except Exception:
                pass
```

---

## Chờ Async Operations (Celery Tasks)

### Pattern: Poll với timeout

```python
import asyncio


async def wait_for_document_processed(
    client: httpx.AsyncClient,
    headers: dict,
    kb_id: str,
    doc_id: str,
    timeout: int = 120,
    interval: int = 2,
) -> dict:
    """Chờ document được xử lý xong, trả về document data."""
    for _ in range(timeout // interval):
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        doc = resp.json()
        status = doc.get("status", "")

        if status == "processed":
            return doc
        if status == "failed":
            raise AssertionError(f"Document processing thất bại: {doc}")

        await asyncio.sleep(interval)

    raise TimeoutError(f"Document {doc_id} chưa xử lý xong sau {timeout} giây")
```

### Pattern: Exponential Backoff

```python
async def poll_with_backoff(
    check_fn,
    max_attempts: int = 10,
    initial_delay: float = 1.0,
    max_delay: float = 30.0,
    backoff_factor: float = 2.0,
):
    """Poll với exponential backoff — dùng cho operations chậm."""
    delay = initial_delay
    for attempt in range(max_attempts):
        result = await check_fn()
        if result:
            return result
        await asyncio.sleep(delay)
        delay = min(delay * backoff_factor, max_delay)
    raise TimeoutError(f"Poll thất bại sau {max_attempts} lần thử")
```

---

## Retry Patterns cho Eventually-Consistent Operations

### Khi nào cần retry?

| Operation | Eventually Consistent? | Cần Retry? |
|-----------|----------------------|-----------|
| Tạo KB → GET KB | Không | Không |
| Upload doc → List docs | Không (PostgreSQL) | Không |
| Upload doc → Chunks trong Milvus | Có (qua Celery) | Có |
| Delete doc → Xóa index ES | Có (qua Celery) | Có |
| Upload doc → Search results | Có (pipeline) | Có |

### Retry Fixture

```python
@pytest.fixture
def retry():
    """Fixture cho retry logic."""
    async def _retry(fn, max_retries=5, delay=2):
        last_error = None
        for attempt in range(max_retries):
            try:
                return await fn()
            except (AssertionError, Exception) as e:
                last_error = e
                if attempt < max_retries - 1:
                    await asyncio.sleep(delay)
        raise last_error
    return _retry
```

---

## Chạy E2E Tests — Các chế độ

```bash
# Toàn bộ E2E suite
pytest tests/e2e/ -v --tb=short

# Chỉ smoke tests
pytest tests/e2e/ -v -m smoke

# Bỏ qua tests chạy lâu
pytest tests/e2e/ -v -m "not slow"

# Chỉ chạy P0 tests (auth + KB + doc)
pytest tests/e2e/test_smoke.py tests/e2e/test_auth_flow.py tests/e2e/test_kb_lifecycle.py -v

# Chạy pipeline tests (cần Celery + Milvus)
pytest tests/e2e/ -v -m pipeline

# Output JUnit XML (cho CI)
pytest tests/e2e/ -v --junitxml=e2e-results.xml

# Verbose với stdout
pytest tests/e2e/ -v -s --tb=long
```
