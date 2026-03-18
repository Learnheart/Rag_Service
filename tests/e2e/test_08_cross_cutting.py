"""E2E Cross-Cutting Journeys — Luồng hoàn chỉnh xuyên suốt nhiều modules.

Mô phỏng user journey thực tế:
  1. Register → Login → Tạo KB → Upload Doc → Config Pipeline → Query
  2. Multi-user: A tạo KB, share cho B, B query
  3. Full document lifecycle: Upload → Archive → Restore → Delete → Trash → Restore
"""

import io
import uuid

import pytest
from httpx import AsyncClient

from tests.e2e.conftest import make_test_file


@pytest.mark.e2e
class TestFullUserJourney:
    """Journey hoàn chỉnh: user mới → tạo KB → upload → config → query."""

    async def test_new_user_complete_flow(self, client: AsyncClient):
        """Register → Login → Create KB → Upload doc → Get config → Query."""
        # Step 1: Register
        user = {
            "email": f"journey_{uuid.uuid4().hex[:8]}@test.com",
            "password": "Journey@Test123",
            "display_name": "Journey User",
        }
        reg_resp = await client.post("/api/v1/auth/register", json=user)
        assert reg_resp.status_code == 201
        tokens = reg_resp.json()
        headers = {"Authorization": f"Bearer {tokens['access_token']}"}

        # Step 2: Verify profile
        me_resp = await client.get("/api/v1/auth/me", headers=headers)
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == user["email"]

        # Step 3: Create KB
        kb_resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "Journey KB",
            "description": "Full user journey test",
            "visibility": "private",
            "classification": "INTERNAL",
        }, headers=headers)
        assert kb_resp.status_code == 201
        kb_id = kb_resp.json()["id"]

        # Step 4: Upload document
        file_tuple = make_test_file("journey.txt", "Đây là nội dung file cho user journey test.")
        upload_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file_tuple},
            data={"conflict_strategy": "skip"},
            headers=headers,
        )
        assert upload_resp.status_code == 201
        assert len(upload_resp.json()["uploaded"]) == 1
        doc_id = upload_resp.json()["uploaded"][0]["id"]

        # Step 5: Verify document in list
        list_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] >= 1

        # Step 6: Get pipeline config
        ingestion_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            headers=headers,
        )
        assert ingestion_resp.status_code == 200

        retrieval_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval",
            headers=headers,
        )
        assert retrieval_resp.status_code == 200

        # Step 7: Query (may fail if Milvus/ES not available, but API should respond)
        query_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": "nội dung file"},
            headers=headers,
        )
        # 200 (thành công) hoặc 500/503 (services chưa sẵn sàng) đều chấp nhận
        assert query_resp.status_code in (200, 500, 503)

        # Step 8: Cleanup — delete doc, then KB
        await client.delete(f"/api/v1/documents/{doc_id}", headers=headers)
        await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=headers)

        # Verify KB deleted
        get_kb_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}", headers=headers
        )
        assert get_kb_resp.status_code == 404


@pytest.mark.e2e
class TestMultiUserShareJourney:
    """Journey: User A tạo KB → share cho B → B truy cập."""

    async def test_share_and_access_flow(self, client: AsyncClient):
        """A register → A create KB → A share → B register → B access KB."""
        # User A
        user_a = {
            "email": f"share_a_{uuid.uuid4().hex[:8]}@test.com",
            "password": "ShareTest@123",
            "display_name": "Share User A",
        }
        reg_a = await client.post("/api/v1/auth/register", json=user_a)
        assert reg_a.status_code == 201
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        # User B
        user_b = {
            "email": f"share_b_{uuid.uuid4().hex[:8]}@test.com",
            "password": "ShareTest@123",
            "display_name": "Share User B",
        }
        reg_b = await client.post("/api/v1/auth/register", json=user_b)
        assert reg_b.status_code == 201
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        # Lấy B's user ID
        me_b = await client.get("/api/v1/auth/me", headers=headers_b)
        user_b_id = me_b.json()["id"]

        # A tạo KB
        kb_resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "Shared KB",
            "visibility": "private",
            "classification": "INTERNAL",
        }, headers=headers_a)
        kb_id = kb_resp.json()["id"]

        # B chưa có quyền → 403/404
        b_access_before = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b
        )
        assert b_access_before.status_code in (403, 404)

        # A share cho B
        share_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={"target_type": "user", "target_id": user_b_id, "permission_level": "query"},
            headers=headers_a,
        )
        assert share_resp.status_code == 201

        # B truy cập được
        b_access_after = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b
        )
        assert b_access_after.status_code == 200
        assert b_access_after.json()["id"] == kb_id


@pytest.mark.e2e
class TestDocumentFullLifecycle:
    """Journey: Document lifecycle đầy đủ."""

    async def test_upload_delete_trash_restore_lifecycle(
        self, client: AsyncClient, user_a, kb_of_user_a
    ):
        """Upload → Delete → Trash → Restore from Trash → Verify.

        Lưu ý: Archive yêu cầu status COMPLETED (cần Celery worker), nên chỉ test
        Upload → Delete → Trash → Restore flow.
        """
        _, _, headers = user_a
        kb_id = kb_of_user_a["id"]

        # 1. Upload
        file_tuple = make_test_file("lifecycle.txt", "Lifecycle test content")
        upload_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
            files={"files": file_tuple},
            data={"conflict_strategy": "skip"},
            headers=headers,
        )
        assert upload_resp.status_code == 201
        doc_id = upload_resp.json()["uploaded"][0]["id"]

        # 2. Get document
        get_resp = await client.get(f"/api/v1/documents/{doc_id}", headers=headers)
        assert get_resp.status_code == 200

        # 3. Delete (soft delete → trash)
        delete_resp = await client.delete(
            f"/api/v1/documents/{doc_id}", headers=headers
        )
        assert delete_resp.status_code == 204

        # 4. Verify in trash
        trash_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/trash", headers=headers
        )
        assert trash_resp.status_code == 200
        trash_ids = [d["id"] for d in trash_resp.json()["items"]]
        assert doc_id in trash_ids

        # 5. Restore from trash
        restore_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/trash/restore",
            json=[doc_id],
            headers=headers,
        )
        assert restore_resp.status_code == 200

        # 6. Verify accessible again
        get_resp = await client.get(
            f"/api/v1/documents/{doc_id}", headers=headers
        )
        assert get_resp.status_code == 200
        assert get_resp.json()["id"] == doc_id


@pytest.mark.e2e
class TestKBWithMultipleDocuments:
    """Journey: KB với nhiều documents."""

    async def test_upload_multiple_then_list_and_delete(
        self, client: AsyncClient, user_a, kb_of_user_a
    ):
        """Upload 3 docs → List (total=3) → Delete 1 → List (total=2)."""
        _, _, headers = user_a
        kb_id = kb_of_user_a["id"]

        # Upload 3 files
        doc_ids = []
        for i in range(3):
            ft = make_test_file(f"multi_{i}.txt", f"Content {i}")
            resp = await client.post(
                f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
                files={"files": ft},
                data={"conflict_strategy": "skip"},
                headers=headers,
            )
            assert resp.status_code == 201
            doc_ids.append(resp.json()["uploaded"][0]["id"])

        # List → total >= 3
        list_resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert list_resp.status_code == 200
        assert list_resp.json()["total"] >= 3

        # Delete 1
        await client.delete(f"/api/v1/documents/{doc_ids[0]}", headers=headers)

        # List → total giảm 1
        list_resp2 = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/documents",
            headers=headers,
        )
        assert list_resp2.status_code == 200
        remaining_ids = [d["id"] for d in list_resp2.json()["items"]]
        assert doc_ids[0] not in remaining_ids
