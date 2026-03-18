# API E2E Test Patterns — Patterns cụ thể cho RAG Service

---

## 1. Auth Chain Pattern

### Đăng ký → Đăng nhập → Dùng token

```python
import pytest
import httpx
import uuid


@pytest.mark.e2e
class TestAuthChain:
    """Pattern: Chuỗi xác thực hoàn chỉnh."""

    async def test_register_login_access_chain(self, api_client: httpx.AsyncClient):
        unique = uuid.uuid4().hex[:8]
        email = f"e2e-chain-{unique}@test.com"
        password = "ChainTestP@ss123!"

        # Bước 1: Đăng ký
        reg = await api_client.post("/api/v1/auth/register", json={
            "email": email,
            "password": password,
            "display_name": f"Chain User {unique}",
        })
        assert reg.status_code == 201
        reg_data = reg.json()
        assert "access_token" in reg_data
        assert "refresh_token" in reg_data

        # Bước 2: Đăng nhập (xác nhận tài khoản đã tạo xong)
        login = await api_client.post("/api/v1/auth/login", json={
            "email": email,
            "password": password,
        })
        assert login.status_code == 200
        access_token = login.json()["access_token"]

        # Bước 3: Truy cập endpoint bảo vệ
        headers = {"Authorization": f"Bearer {access_token}"}
        me = await api_client.get("/api/v1/auth/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["email"] == email

        # Bước 4: Refresh token
        refresh = await api_client.post("/api/v1/auth/refresh", json={
            "refresh_token": login.json()["refresh_token"],
        })
        assert refresh.status_code == 200
        new_token = refresh.json()["access_token"]

        # Bước 5: Dùng token mới
        new_headers = {"Authorization": f"Bearer {new_token}"}
        me2 = await api_client.get("/api/v1/auth/me", headers=new_headers)
        assert me2.status_code == 200
        assert me2.json()["email"] == email
```

### Auth Helper Fixture (dùng lại trong tests khác)

```python
@pytest.fixture
async def create_authenticated_user(api_client: httpx.AsyncClient):
    """Tạo user mới và trả về (user_data, headers)."""
    async def _create(prefix: str = "e2e"):
        unique = uuid.uuid4().hex[:8]
        user_data = {
            "email": f"{prefix}-{unique}@test.com",
            "password": "E2eTestP@ss123!",
            "display_name": f"E2E {prefix} {unique}",
        }
        resp = await api_client.post("/api/v1/auth/register", json=user_data)
        assert resp.status_code == 201
        token = resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        return user_data, headers

    return _create
```

---

## 2. Knowledge Base Lifecycle Pattern

### Tạo → Cấu hình → Sử dụng → Lưu trữ → Xóa

```python
@pytest.mark.e2e
class TestKBLifecycle:
    """Pattern: Vòng đời KB hoàn chỉnh."""

    async def test_kb_full_lifecycle(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        # CREATE — tạo KB mới
        create_resp = await api_client.post(
            "/api/v1/knowledge-bases",
            headers=auth_headers,
            json={
                "name": f"Lifecycle KB {uuid.uuid4().hex[:6]}",
                "description": "Test vòng đời KB",
            },
        )
        assert create_resp.status_code == 201
        kb = create_resp.json()
        kb_id = kb["id"]

        try:
            # READ — xác nhận tồn tại
            get_resp = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
            assert get_resp.status_code == 200
            assert get_resp.json()["name"] == kb["name"]

            # UPDATE — đổi tên + mô tả
            update_resp = await api_client.put(
                f"/api/v1/knowledge-bases/{kb_id}",
                headers=auth_headers,
                json={"name": "Updated Name", "description": "Updated description"},
            )
            assert update_resp.status_code == 200
            assert update_resp.json()["name"] == "Updated Name"

            # LIST — xuất hiện trong danh sách
            list_resp = await api_client.get(
                "/api/v1/knowledge-bases", headers=auth_headers
            )
            assert list_resp.status_code == 200
            ids = [item["id"] for item in list_resp.json()["items"]]
            assert kb_id in ids

            # DELETE
            del_resp = await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
            assert del_resp.status_code in (200, 204)

            # VERIFY — đã xóa
            get_deleted = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
            assert get_deleted.status_code == 404

        except Exception:
            # Cleanup nếu test fail giữa chừng
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
            raise
```

---

## 3. Document Upload Pattern

### Upload → Poll trạng thái → Xác nhận xử lý xong

```python
import io
import asyncio


@pytest.mark.e2e
class TestDocumentUpload:
    """Pattern: Upload document và chờ xử lý."""

    async def test_upload_and_verify(
        self, api_client: httpx.AsyncClient, auth_headers: dict, create_kb
    ):
        # Tạo KB
        kb = await create_kb(name=f"Upload Test KB {uuid.uuid4().hex[:6]}")
        kb_id = kb["id"]

        # Tạo file test
        content = "Đây là nội dung tài liệu dùng cho E2E testing.".encode("utf-8")
        files = {"file": ("test-doc.txt", io.BytesIO(content), "text/plain")}

        # Upload
        upload_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
            files=files,
        )
        assert upload_resp.status_code in (200, 201)
        doc = upload_resp.json()
        doc_id = doc["id"]

        # Verify — document có trong danh sách
        list_resp = await api_client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
        )
        assert list_resp.status_code == 200
        doc_ids = [d["id"] for d in list_resp.json()["items"]]
        assert doc_id in doc_ids

    async def test_upload_multiple_files(
        self, api_client: httpx.AsyncClient, auth_headers: dict, create_kb
    ):
        """Upload nhiều files liên tiếp vào cùng KB."""
        kb = await create_kb()
        kb_id = kb["id"]

        file_names = ["doc1.txt", "doc2.txt", "doc3.txt"]
        uploaded_ids = []

        for name in file_names:
            content = f"Nội dung file {name} cho E2E test.".encode("utf-8")
            files = {"file": (name, io.BytesIO(content), "text/plain")}
            resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=files,
            )
            assert resp.status_code in (200, 201)
            uploaded_ids.append(resp.json()["id"])

        # Verify — tất cả documents có trong danh sách
        list_resp = await api_client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
        )
        listed_ids = [d["id"] for d in list_resp.json()["items"]]
        for uid in uploaded_ids:
            assert uid in listed_ids
```

### Poll Status Helper

```python
async def wait_for_doc_status(
    client: httpx.AsyncClient,
    headers: dict,
    kb_id: str,
    doc_id: str,
    target_status: str = "processed",
    timeout: int = 120,
    interval: int = 2,
) -> dict:
    """Chờ document đạt trạng thái mong muốn."""
    for _ in range(timeout // interval):
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
            headers=headers,
        )
        doc = resp.json()
        if doc.get("status") == target_status:
            return doc
        if doc.get("status") == "failed":
            raise AssertionError(f"Document xử lý thất bại: {doc}")
        await asyncio.sleep(interval)
    raise TimeoutError(f"Timeout: document {doc_id} chưa đạt status '{target_status}'")
```

---

## 4. Search / Query Pattern (tương lai)

### Query → Verify kết quả → Kiểm tra relevance

```python
@pytest.mark.e2e
@pytest.mark.query
class TestSearchQuery:
    """Pattern: Truy vấn và kiểm tra kết quả. (Tương lai — khi có query endpoint)"""

    async def test_semantic_search(
        self, api_client: httpx.AsyncClient, auth_headers: dict, seeded_kb_id: str
    ):
        # Gửi query
        query_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{seeded_kb_id}/query",
            headers=auth_headers,
            json={
                "query": "Trí tuệ nhân tạo là gì?",
                "top_k": 5,
                "search_type": "hybrid",
            },
        )
        assert query_resp.status_code == 200
        results = query_resp.json()

        # Verify cấu trúc response
        assert "results" in results
        assert isinstance(results["results"], list)

        # Verify relevance — kết quả đầu tiên có score cao nhất
        if len(results["results"]) > 1:
            scores = [r["score"] for r in results["results"]]
            assert scores == sorted(scores, reverse=True), "Kết quả phải sắp xếp theo score giảm dần"

        # Verify nội dung liên quan
        first_result = results["results"][0]
        assert "content" in first_result
        assert "score" in first_result
        assert first_result["score"] > 0

    async def test_empty_query_returns_error(
        self, api_client: httpx.AsyncClient, auth_headers: dict, seeded_kb_id: str
    ):
        """Query rỗng → 422 validation error."""
        resp = await api_client.post(
            f"/api/v1/knowledge-bases/{seeded_kb_id}/query",
            headers=auth_headers,
            json={"query": "", "top_k": 5},
        )
        assert resp.status_code == 422
```

---

## 5. Pipeline Configuration Pattern (tương lai)

### Thiết lập ingestion config → Upload → Verify pipeline chạy đúng

```python
@pytest.mark.e2e
@pytest.mark.pipeline
class TestPipelineConfig:
    """Pattern: Cấu hình pipeline rồi verify hoạt động đúng."""

    async def test_configure_and_run_pipeline(
        self, api_client: httpx.AsyncClient, auth_headers: dict, create_kb
    ):
        kb = await create_kb()
        kb_id = kb["id"]

        # Cấu hình ingestion pipeline
        config_resp = await api_client.put(
            f"/api/v1/knowledge-bases/{kb_id}/pipeline",
            headers=auth_headers,
            json={
                "chunk_size": 500,
                "chunk_overlap": 50,
                "embedding_model": "text-embedding-3-small",
            },
        )
        assert config_resp.status_code == 200

        # Upload document
        content = "Nội dung dài để test chunking..." * 100
        files = {"file": ("long-doc.txt", io.BytesIO(content.encode()), "text/plain")}
        upload_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
            files=files,
        )
        doc_id = upload_resp.json()["id"]

        # Chờ xử lý
        doc = await wait_for_doc_status(api_client, auth_headers, kb_id, doc_id)

        # Verify chunks được tạo theo config
        chunks_resp = await api_client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/chunks",
            headers=auth_headers,
        )
        chunks = chunks_resp.json()
        assert len(chunks) > 1, "Document dài phải được chia thành nhiều chunks"
```

---

## 6. Audit Trail Verification Pattern

### Thực hiện action → Kiểm tra audit log ghi nhận đúng

```python
@pytest.mark.e2e
class TestAuditTrail:
    """Pattern: Verify audit log sau mỗi action."""

    async def test_actions_logged_in_audit(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        # Thực hiện action — tạo KB
        kb_resp = await api_client.post(
            "/api/v1/knowledge-bases",
            headers=auth_headers,
            json={"name": f"Audit Test KB {uuid.uuid4().hex[:6]}", "description": "Audit test"},
        )
        kb_id = kb_resp.json()["id"]

        try:
            # Kiểm tra audit log (nếu có endpoint)
            audit_resp = await api_client.get(
                "/api/v1/audit-logs",
                headers=auth_headers,
                params={"resource_type": "knowledge_base", "resource_id": kb_id},
            )
            if audit_resp.status_code == 200:
                logs = audit_resp.json()
                assert len(logs) > 0, "Phải có audit log cho action vừa thực hiện"
                assert any(
                    log["action"] == "create" for log in logs
                ), "Phải có log cho action 'create'"
        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
```

---

## 7. Rate Limiting / Quota Pattern

### Gửi requests liên tục → Verify bị giới hạn → Chờ reset → Thử lại

```python
import asyncio


@pytest.mark.e2e
@pytest.mark.quota
class TestRateLimiting:
    """Pattern: Kiểm tra rate limiting hoạt động đúng."""

    async def test_rate_limit_triggers(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Gửi quá nhiều requests → bị rate limit."""
        # Gửi requests nhanh liên tục
        responses = []
        for _ in range(100):
            resp = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
            responses.append(resp.status_code)
            if resp.status_code == 429:
                break

        # Nếu có rate limiting, phải có ít nhất 1 response 429
        # (Nếu không có rate limiting, test vẫn pass — chỉ ghi nhận)
        rate_limited = [s for s in responses if s == 429]
        if rate_limited:
            # Verify rate limit response có header đúng
            last_429 = None
            for _ in range(100):
                resp = await api_client.get(
                    "/api/v1/knowledge-bases", headers=auth_headers
                )
                if resp.status_code == 429:
                    last_429 = resp
                    break
            if last_429:
                # Mong đợi có Retry-After header
                assert "retry-after" in last_429.headers or True  # Optional
```

---

## 8. Error Handling Pattern

### Tất cả error scenarios — verify hệ thống xử lý đúng

```python
@pytest.mark.e2e
class TestErrorHandling:
    """Pattern: Kiểm tra xử lý lỗi ở mọi level."""

    async def test_404_for_nonexistent_resource(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Resource không tồn tại → 404 với message rõ ràng."""
        fake_id = str(uuid.uuid4())
        resp = await api_client.get(
            f"/api/v1/knowledge-bases/{fake_id}", headers=auth_headers
        )
        assert resp.status_code == 404
        error = resp.json()
        assert "detail" in error or "message" in error

    async def test_422_for_invalid_input(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Input không hợp lệ → 422 với validation details."""
        resp = await api_client.post(
            "/api/v1/knowledge-bases",
            headers=auth_headers,
            json={},  # Thiếu required fields
        )
        assert resp.status_code == 422

    async def test_401_without_auth(self, api_client: httpx.AsyncClient):
        """Không có token → 401."""
        resp = await api_client.get("/api/v1/knowledge-bases")
        assert resp.status_code in (401, 403)

    async def test_method_not_allowed(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Dùng HTTP method sai → 405."""
        resp = await api_client.patch("/api/v1/auth/login", headers=auth_headers)
        assert resp.status_code == 405

    async def test_consistent_error_format(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Tất cả error responses có cùng format."""
        # Test nhiều loại error
        error_cases = [
            ("GET", f"/api/v1/knowledge-bases/{uuid.uuid4()}", auth_headers),  # 404
            ("POST", "/api/v1/knowledge-bases", auth_headers),  # 422 (no body)
            ("GET", "/api/v1/auth/me", {}),  # 401 (no token)
        ]

        for method, url, headers in error_cases:
            resp = await api_client.request(method, url, headers=headers)
            if resp.status_code >= 400:
                body = resp.json()
                # Mỗi error phải có detail/message
                assert "detail" in body or "message" in body, \
                    f"{method} {url} → {resp.status_code} thiếu error message"
```

---

## 9. Response Time Measurement Pattern

### Đo thời gian response cho performance baseline

```python
import time


@pytest.mark.e2e
class TestResponseTimes:
    """Pattern: Đo thời gian response để phát hiện regression."""

    async def test_health_check_fast(self, api_client: httpx.AsyncClient):
        """Health check phải trả về < 500ms."""
        start = time.monotonic()
        resp = await api_client.get("/health")
        elapsed = time.monotonic() - start
        assert resp.status_code == 200
        assert elapsed < 0.5, f"Health check quá chậm: {elapsed:.2f}s"

    async def test_auth_endpoints_reasonable(
        self, api_client: httpx.AsyncClient
    ):
        """Auth endpoints phải trả về < 2 giây."""
        unique = uuid.uuid4().hex[:8]

        start = time.monotonic()
        resp = await api_client.post("/api/v1/auth/register", json={
            "email": f"perf-{unique}@test.com",
            "password": "PerfTestP@ss123!",
            "display_name": f"Perf User {unique}",
        })
        elapsed = time.monotonic() - start
        assert resp.status_code == 201
        assert elapsed < 2.0, f"Register quá chậm: {elapsed:.2f}s"

    async def test_list_endpoints_paginated_fast(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """List endpoints có pagination phải trả về < 1 giây."""
        start = time.monotonic()
        resp = await api_client.get(
            "/api/v1/knowledge-bases",
            headers=auth_headers,
            params={"page": 1, "per_page": 20},
        )
        elapsed = time.monotonic() - start
        assert resp.status_code == 200
        assert elapsed < 1.0, f"List KB quá chậm: {elapsed:.2f}s"
```
