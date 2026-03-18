# Chiến lược E2E Test cấp API — Patterns chi tiết cho RAG Service

---

## 1. Auth Flow E2E

### Luồng hoàn chỉnh: Register → Login → Access → Refresh → Dùng token mới

```python
import pytest
import httpx
import uuid


@pytest.mark.e2e
class TestAuthFlowE2E:
    """Test toàn bộ luồng xác thực từ đăng ký đến sử dụng hệ thống."""

    async def test_full_auth_lifecycle(self, api_client: httpx.AsyncClient):
        unique = uuid.uuid4().hex[:8]
        email = f"e2e-auth-{unique}@test.com"
        password = "E2eSecureP@ss123!"

        # Bước 1: Đăng ký tài khoản mới
        register_resp = await api_client.post("/api/v1/auth/register", json={
            "email": email,
            "password": password,
            "display_name": f"E2E Auth User {unique}",
        })
        assert register_resp.status_code == 201
        tokens = register_resp.json()
        assert "access_token" in tokens
        assert "refresh_token" in tokens

        # Bước 2: Đăng nhập với tài khoản vừa tạo
        login_resp = await api_client.post("/api/v1/auth/login", json={
            "email": email,
            "password": password,
        })
        assert login_resp.status_code == 200
        login_tokens = login_resp.json()
        access_token = login_tokens["access_token"]
        refresh_token = login_tokens["refresh_token"]

        # Bước 3: Truy cập endpoint được bảo vệ
        headers = {"Authorization": f"Bearer {access_token}"}
        me_resp = await api_client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 200
        user_data = me_resp.json()
        assert user_data["email"] == email

        # Bước 4: Refresh token
        refresh_resp = await api_client.post("/api/v1/auth/refresh", json={
            "refresh_token": refresh_token,
        })
        assert refresh_resp.status_code == 200
        new_tokens = refresh_resp.json()
        new_access_token = new_tokens["access_token"]

        # Bước 5: Dùng token mới truy cập endpoint
        new_headers = {"Authorization": f"Bearer {new_access_token}"}
        me_resp2 = await api_client.get("/api/v1/auth/me", headers=new_headers)
        assert me_resp2.status_code == 200
        assert me_resp2.json()["email"] == email

    async def test_invalid_credentials_rejected(self, api_client: httpx.AsyncClient):
        """Đăng nhập sai mật khẩu → bị từ chối."""
        resp = await api_client.post("/api/v1/auth/login", json={
            "email": "nonexistent@test.com",
            "password": "WrongPassword123!",
        })
        assert resp.status_code in (401, 404)

    async def test_invalid_token_rejected(self, api_client: httpx.AsyncClient):
        """Token không hợp lệ → 401."""
        headers = {"Authorization": "Bearer invalid-token-here"}
        resp = await api_client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 401

    async def test_missing_token_rejected(self, api_client: httpx.AsyncClient):
        """Không có token → 401/403."""
        resp = await api_client.get("/api/v1/auth/me")
        assert resp.status_code in (401, 403)

    async def test_duplicate_email_registration(self, api_client: httpx.AsyncClient):
        """Đăng ký email đã tồn tại → lỗi."""
        unique = uuid.uuid4().hex[:8]
        email = f"e2e-dup-{unique}@test.com"
        user_data = {
            "email": email,
            "password": "E2eSecureP@ss123!",
            "display_name": "Dup User",
        }

        # Đăng ký lần 1 → thành công
        resp1 = await api_client.post("/api/v1/auth/register", json=user_data)
        assert resp1.status_code == 201

        # Đăng ký lần 2 cùng email → thất bại
        resp2 = await api_client.post("/api/v1/auth/register", json=user_data)
        assert resp2.status_code in (400, 409, 422)
```

---

## 2. Knowledge Base Management E2E

### Luồng: Create → Update → List → Delete → Verify cascade

```python
@pytest.mark.e2e
class TestKBManagementE2E:
    """Test toàn bộ vòng đời Knowledge Base qua API."""

    async def test_kb_full_crud_lifecycle(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        # CREATE
        create_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"E2E Test KB {uuid.uuid4().hex[:6]}",
            "description": "Knowledge base tạo bởi E2E test",
        })
        assert create_resp.status_code == 201
        kb = create_resp.json()
        kb_id = kb["id"]
        assert kb["name"].startswith("E2E Test KB")

        # READ — lấy chi tiết
        get_resp = await api_client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == kb_id

        # LIST — xuất hiện trong danh sách
        list_resp = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
        assert list_resp.status_code == 200
        kb_ids = [item["id"] for item in list_resp.json()["items"]]
        assert kb_id in kb_ids

        # UPDATE
        update_resp = await api_client.put(
            f"/api/v1/knowledge-bases/{kb_id}",
            headers=auth_headers,
            json={"name": "Updated KB Name", "description": "Updated description"},
        )
        assert update_resp.status_code == 200
        assert update_resp.json()["name"] == "Updated KB Name"

        # DELETE
        delete_resp = await api_client.delete(
            f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
        )
        assert delete_resp.status_code in (200, 204)

        # VERIFY — không còn trong danh sách
        list_after = await api_client.get("/api/v1/knowledge-bases", headers=auth_headers)
        kb_ids_after = [item["id"] for item in list_after.json()["items"]]
        assert kb_id not in kb_ids_after

    async def test_kb_not_found(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Truy cập KB không tồn tại → 404."""
        fake_id = str(uuid.uuid4())
        resp = await api_client.get(
            f"/api/v1/knowledge-bases/{fake_id}", headers=auth_headers
        )
        assert resp.status_code == 404
```

---

## 3. Document Lifecycle E2E

### Luồng: Upload → Check status → List → Delete → Trash/Restore

```python
import io


@pytest.mark.e2e
class TestDocumentLifecycleE2E:
    """Test toàn bộ vòng đời document: upload → xử lý → xóa → khôi phục."""

    async def test_document_upload_and_lifecycle(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        # Tạo KB trước
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"Doc Test KB {uuid.uuid4().hex[:6]}",
            "description": "KB cho document lifecycle test",
        })
        assert kb_resp.status_code == 201
        kb_id = kb_resp.json()["id"]

        try:
            # UPLOAD — tạo file test
            file_content = b"This is a test document for E2E testing."
            files = {"file": ("test-document.txt", io.BytesIO(file_content), "text/plain")}
            upload_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=files,
            )
            assert upload_resp.status_code in (200, 201)
            doc = upload_resp.json()
            doc_id = doc["id"]

            # LIST — document xuất hiện trong danh sách
            list_resp = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
            )
            assert list_resp.status_code == 200
            doc_ids = [d["id"] for d in list_resp.json()["items"]]
            assert doc_id in doc_ids

            # DELETE (soft delete / trash)
            delete_resp = await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
                headers=auth_headers,
            )
            assert delete_resp.status_code in (200, 204)

        finally:
            # Cleanup: xóa KB
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )

    async def test_upload_invalid_file_rejected(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Upload file không hợp lệ → bị từ chối."""
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"Invalid File KB {uuid.uuid4().hex[:6]}",
            "description": "Test invalid file upload",
        })
        kb_id = kb_resp.json()["id"]

        try:
            # Upload file rỗng hoặc định dạng không hỗ trợ
            files = {"file": ("malware.exe", io.BytesIO(b"\x00\x00"), "application/x-executable")}
            resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=files,
            )
            # Mong đợi bị từ chối
            assert resp.status_code in (400, 415, 422)
        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
```

---

## 4. Ingestion Pipeline E2E (Tương lai — khi có Celery + Milvus + ES)

### Luồng: Upload doc → Celery xử lý → Chunks trong PostgreSQL → Vectors trong Milvus → Index trong ES

```python
@pytest.mark.e2e
@pytest.mark.pipeline
class TestIngestionPipelineE2E:
    """
    Test pipeline ingestion hoàn chỉnh.
    Yêu cầu: Celery workers đang chạy, Milvus và Elasticsearch đã khởi động.
    """

    async def test_document_ingestion_pipeline(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        # Tạo KB
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"Pipeline KB {uuid.uuid4().hex[:6]}",
            "description": "Test ingestion pipeline",
        })
        kb_id = kb_resp.json()["id"]

        try:
            # Upload document có nội dung thực
            content = """
            Trí tuệ nhân tạo (AI) là một lĩnh vực khoa học máy tính
            tập trung vào việc tạo ra máy móc thông minh có khả năng
            thực hiện các công việc thường đòi hỏi trí tuệ con người.
            Học máy (Machine Learning) là một nhánh của AI.
            """.encode("utf-8")
            files = {"file": ("ai-overview.txt", io.BytesIO(content), "text/plain")}
            upload_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=files,
            )
            assert upload_resp.status_code in (200, 201)
            doc_id = upload_resp.json()["id"]

            # POLL — chờ worker xử lý xong (timeout 120 giây)
            import asyncio
            for attempt in range(60):
                status_resp = await api_client.get(
                    f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}",
                    headers=auth_headers,
                )
                doc_status = status_resp.json().get("status", "")
                if doc_status == "processed":
                    break
                if doc_status == "failed":
                    pytest.fail(f"Document processing thất bại: {status_resp.json()}")
                await asyncio.sleep(2)
            else:
                pytest.fail("Document processing timeout sau 120 giây")

            # VERIFY — chunks đã được tạo
            chunks_resp = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}/documents/{doc_id}/chunks",
                headers=auth_headers,
            )
            assert chunks_resp.status_code == 200
            chunks = chunks_resp.json()
            assert len(chunks) > 0, "Phải có ít nhất 1 chunk sau khi xử lý"

        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
```

---

## 5. Retrieval Pipeline E2E (Tương lai — khi có Query endpoint)

### Luồng: Query → Hybrid search (Milvus + ES) → Rerank → LLM generate

```python
@pytest.mark.e2e
@pytest.mark.query
class TestRetrievalPipelineE2E:
    """
    Test pipeline truy vấn hoàn chỉnh.
    Yêu cầu: Documents đã được ingested, Milvus + ES đã sẵn sàng.
    """

    async def test_query_returns_relevant_results(
        self, api_client: httpx.AsyncClient, auth_headers: dict, seeded_kb_id: str
    ):
        # Gửi query
        query_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{seeded_kb_id}/query",
            headers=auth_headers,
            json={"query": "Trí tuệ nhân tạo là gì?", "top_k": 5},
        )
        assert query_resp.status_code == 200
        results = query_resp.json()

        # Verify kết quả
        assert "results" in results
        assert len(results["results"]) > 0
        assert "score" in results["results"][0]
        assert "content" in results["results"][0]

    async def test_query_empty_kb_returns_empty(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Query KB rỗng → trả về danh sách rỗng, không lỗi."""
        # Tạo KB rỗng
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"Empty KB {uuid.uuid4().hex[:6]}",
            "description": "KB rỗng để test query",
        })
        kb_id = kb_resp.json()["id"]

        try:
            query_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/query",
                headers=auth_headers,
                json={"query": "Test query", "top_k": 5},
            )
            assert query_resp.status_code == 200
            assert len(query_resp.json()["results"]) == 0
        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )
```

---

## 6. Quota Enforcement E2E

### Luồng: Tạo KB đến giới hạn → Verify lỗi → Xóa → Tạo lại thành công

```python
@pytest.mark.e2e
@pytest.mark.quota
class TestQuotaEnforcementE2E:
    """Test quota và rate limiting hoạt động đúng."""

    async def test_kb_quota_enforcement(
        self, api_client: httpx.AsyncClient, auth_headers: dict, kb_quota_limit: int
    ):
        """Tạo KB vượt quota → nhận lỗi → xóa bớt → tạo lại thành công."""
        created_kb_ids = []

        try:
            # Tạo KB đến giới hạn
            for i in range(kb_quota_limit):
                resp = await api_client.post(
                    "/api/v1/knowledge-bases",
                    headers=auth_headers,
                    json={"name": f"Quota KB {i}", "description": "Quota test"},
                )
                if resp.status_code == 201:
                    created_kb_ids.append(resp.json()["id"])

            # Tạo thêm 1 → bị từ chối
            over_resp = await api_client.post(
                "/api/v1/knowledge-bases",
                headers=auth_headers,
                json={"name": "Over Quota KB", "description": "Should fail"},
            )
            assert over_resp.status_code in (403, 429)

            # Xóa 1 KB
            if created_kb_ids:
                await api_client.delete(
                    f"/api/v1/knowledge-bases/{created_kb_ids.pop()}",
                    headers=auth_headers,
                )

            # Tạo lại → thành công
            retry_resp = await api_client.post(
                "/api/v1/knowledge-bases",
                headers=auth_headers,
                json={"name": "Retry KB", "description": "After freeing quota"},
            )
            assert retry_resp.status_code == 201
            created_kb_ids.append(retry_resp.json()["id"])

        finally:
            # Cleanup tất cả
            for kb_id in created_kb_ids:
                await api_client.delete(
                    f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
                )
```

---

## 7. Multi-User Sharing E2E

### Luồng: User A tạo KB → Chia sẻ cho User B → User B truy vấn thành công

```python
@pytest.mark.e2e
@pytest.mark.sharing
class TestMultiUserSharingE2E:
    """Test luồng chia sẻ knowledge base giữa nhiều người dùng."""

    async def test_share_kb_between_users(self, api_client: httpx.AsyncClient):
        # Tạo User A
        user_a = await self._create_user(api_client, "user-a")
        headers_a = {"Authorization": f"Bearer {user_a['access_token']}"}

        # Tạo User B
        user_b = await self._create_user(api_client, "user-b")
        headers_b = {"Authorization": f"Bearer {user_b['access_token']}"}

        # User A tạo KB
        kb_resp = await api_client.post(
            "/api/v1/knowledge-bases",
            headers=headers_a,
            json={"name": "Shared KB", "description": "Test sharing"},
        )
        kb_id = kb_resp.json()["id"]

        try:
            # User B chưa có quyền → không truy cập được
            forbidden_resp = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b
            )
            assert forbidden_resp.status_code in (403, 404)

            # User A chia sẻ cho User B
            share_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/permissions",
                headers=headers_a,
                json={"user_id": user_b["user_id"], "role": "viewer"},
            )
            assert share_resp.status_code in (200, 201)

            # User B truy cập thành công
            access_resp = await api_client.get(
                f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b
            )
            assert access_resp.status_code == 200

        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=headers_a
            )

    @staticmethod
    async def _create_user(client: httpx.AsyncClient, prefix: str) -> dict:
        unique = uuid.uuid4().hex[:8]
        email = f"e2e-{prefix}-{unique}@test.com"
        resp = await client.post("/api/v1/auth/register", json={
            "email": email,
            "password": "E2eSecureP@ss123!",
            "display_name": f"E2E {prefix} {unique}",
        })
        data = resp.json()
        return {
            "access_token": data["access_token"],
            "user_id": data.get("user_id", ""),
            "email": email,
        }
```

---

## 8. Error Recovery E2E

### Luồng: Thao tác lỗi → Verify error response → Thao tác đúng → Thành công

```python
@pytest.mark.e2e
class TestErrorRecoveryE2E:
    """Test hệ thống xử lý lỗi đúng cách và phục hồi được."""

    async def test_upload_invalid_then_valid(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Upload file lỗi → nhận error → upload file đúng → thành công."""
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": f"Error Recovery KB {uuid.uuid4().hex[:6]}",
            "description": "Test error recovery",
        })
        kb_id = kb_resp.json()["id"]

        try:
            # Upload file không hợp lệ
            bad_files = {"file": ("bad.exe", io.BytesIO(b"\x00"), "application/x-executable")}
            bad_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=bad_files,
            )
            assert bad_resp.status_code in (400, 415, 422)

            # Upload file hợp lệ → phải thành công
            good_files = {"file": ("good.txt", io.BytesIO(b"Valid content"), "text/plain")}
            good_resp = await api_client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents",
                headers=auth_headers,
                files=good_files,
            )
            assert good_resp.status_code in (200, 201)

        finally:
            await api_client.delete(
                f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
            )

    async def test_operations_after_deleted_resource(
        self, api_client: httpx.AsyncClient, auth_headers: dict
    ):
        """Thao tác trên resource đã xóa → 404, hệ thống không crash."""
        # Tạo rồi xóa KB
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=auth_headers, json={
            "name": "To Be Deleted", "description": "Will delete",
        })
        kb_id = kb_resp.json()["id"]
        await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)

        # Thao tác trên KB đã xóa → 404
        get_resp = await api_client.get(
            f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers
        )
        assert get_resp.status_code == 404

        upload_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=auth_headers,
            files={"file": ("test.txt", io.BytesIO(b"test"), "text/plain")},
        )
        assert upload_resp.status_code == 404
```

---

## 9. Complete User Journey E2E (Smoke Test)

### Luồng: Register → Login → Create KB → Upload doc → (Query) → Cleanup

```python
@pytest.mark.e2e
@pytest.mark.smoke
class TestCompleteUserJourneyE2E:
    """Smoke test: đi qua toàn bộ happy path nhanh nhất."""

    async def test_complete_happy_path(self, api_client: httpx.AsyncClient):
        unique = uuid.uuid4().hex[:8]

        # 1. Đăng ký
        register_resp = await api_client.post("/api/v1/auth/register", json={
            "email": f"e2e-smoke-{unique}@test.com",
            "password": "E2eSecureP@ss123!",
            "display_name": f"Smoke Test User {unique}",
        })
        assert register_resp.status_code == 201
        token = register_resp.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        # 2. Xác nhận đã đăng nhập
        me_resp = await api_client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 200

        # 3. Tạo Knowledge Base
        kb_resp = await api_client.post("/api/v1/knowledge-bases", headers=headers, json={
            "name": f"Smoke KB {unique}",
            "description": "Smoke test knowledge base",
        })
        assert kb_resp.status_code == 201
        kb_id = kb_resp.json()["id"]

        # 4. Upload document
        files = {"file": ("smoke-test.txt", io.BytesIO(b"Smoke test content"), "text/plain")}
        upload_resp = await api_client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
            files=files,
        )
        assert upload_resp.status_code in (200, 201)

        # 5. Verify document trong danh sách
        list_resp = await api_client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert list_resp.status_code == 200
        assert len(list_resp.json()["items"]) > 0

        # 6. Cleanup
        await api_client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=headers)
```
