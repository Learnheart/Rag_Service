"""E2E Knowledge Base Lifecycle — CRUD + pagination + authorization.

Journeys:
  1. Create → Get → Update → Delete (full CRUD)
  2. List + Pagination
  3. Cross-user isolation (user B không truy cập được KB private của user A)
"""

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.e2e
class TestKBCreateAndGet:
    """Journey: Tạo KB → Lấy chi tiết."""

    async def test_create_kb_returns_correct_data(self, client: AsyncClient, auth_headers):
        """POST /knowledge-bases → 201 + data chính xác."""
        payload = {
            "name": "Test Knowledge Base",
            "description": "Mô tả KB cho E2E test",
            "visibility": "private",
            "classification": "INTERNAL",
        }
        resp = await client.post("/api/v1/knowledge-bases", json=payload, headers=auth_headers)
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == payload["name"]
        assert data["description"] == payload["description"]
        assert data["visibility"] == "private"
        assert data["classification"] == "INTERNAL"
        assert data["document_count"] == 0
        assert "id" in data
        assert "created_at" in data

    async def test_get_kb_by_id(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """GET /knowledge-bases/{id} → 200 + data khớp."""
        kb_id = kb_of_user_a["id"]
        resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == kb_id
        assert data["name"] == kb_of_user_a["name"]

    async def test_create_kb_public_visibility(self, client: AsyncClient, auth_headers):
        """Tạo KB với visibility=public → OK."""
        resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "Public KB",
            "visibility": "public",
            "classification": "PUBLIC",
        }, headers=auth_headers)
        assert resp.status_code == 201
        assert resp.json()["visibility"] == "public"


@pytest.mark.e2e
class TestKBUpdate:
    """Journey: Update KB."""

    async def test_update_kb_name_and_description(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """PUT /knowledge-bases/{id} → 200 + fields cập nhật."""
        kb_id = kb_of_user_a["id"]
        resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
            "name": "Updated KB Name",
            "description": "Mô tả đã cập nhật",
        }, headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Updated KB Name"
        assert data["description"] == "Mô tả đã cập nhật"

    async def test_update_kb_visibility(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Thay đổi visibility từ private → public."""
        kb_id = kb_of_user_a["id"]
        resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
            "visibility": "public",
        }, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["visibility"] == "public"

    async def test_update_kb_classification(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Thay đổi classification level."""
        kb_id = kb_of_user_a["id"]
        resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
            "classification": "CONFIDENTIAL",
        }, headers=auth_headers)
        assert resp.status_code == 200
        assert resp.json()["classification"] == "CONFIDENTIAL"


@pytest.mark.e2e
class TestKBDelete:
    """Journey: Xóa KB."""

    async def test_delete_kb_returns_204(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """DELETE /knowledge-bases/{id} → 204."""
        kb_id = kb_of_user_a["id"]
        resp = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        assert resp.status_code == 204

    async def test_get_deleted_kb_returns_404(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Xóa KB → GET lại → 404."""
        kb_id = kb_of_user_a["id"]
        await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
        assert resp.status_code == 404


@pytest.mark.e2e
class TestKBList:
    """Journey: Liệt kê KBs + pagination."""

    async def test_list_kbs_empty(self, client: AsyncClient, auth_headers):
        """GET /knowledge-bases → items=[], total=0 khi chưa tạo."""
        resp = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["items"] == []
        assert data["total"] == 0

    async def test_list_kbs_after_create(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Tạo KB → list → có 1 item."""
        resp = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        kb_ids = [item["id"] for item in data["items"]]
        assert kb_of_user_a["id"] in kb_ids

    async def test_list_kbs_pagination(self, client: AsyncClient, auth_headers):
        """Tạo 3 KBs → list page_size=2 → đúng pagination."""
        for i in range(3):
            await client.post("/api/v1/knowledge-bases", json={
                "name": f"Pagination KB {i}",
                "visibility": "private",
                "classification": "INTERNAL",
            }, headers=auth_headers)

        # Page 1, size 2
        resp = await client.get("/api/v1/knowledge-bases?page=1&page_size=2", headers=auth_headers)
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["items"]) == 2
        assert data["total"] == 3
        assert data["page"] == 1
        assert data["total_pages"] == 2

        # Page 2, size 2
        resp2 = await client.get("/api/v1/knowledge-bases?page=2&page_size=2", headers=auth_headers)
        data2 = resp2.json()
        assert len(data2["items"]) == 1
        assert data2["page"] == 2


@pytest.mark.e2e
class TestKBAuthorization:
    """Authorization: user B không được truy cập KB private của user A."""

    async def test_user_b_cannot_get_private_kb_of_user_a(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → GET KB private của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b)
        assert resp.status_code in (403, 404)

    async def test_user_b_cannot_update_kb_of_user_a(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → PUT KB của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
            "name": "Hacked Name",
        }, headers=headers_b)
        assert resp.status_code in (403, 404)

    async def test_user_b_cannot_delete_kb_of_user_a(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → DELETE KB của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b)
        assert resp.status_code in (403, 404)


@pytest.mark.e2e
class TestKBValidation:
    """Validation: dữ liệu đầu vào không hợp lệ."""

    async def test_create_kb_empty_name(self, client: AsyncClient, auth_headers):
        """Name trống → 422."""
        resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "",
            "visibility": "private",
        }, headers=auth_headers)
        assert resp.status_code == 422

    async def test_create_kb_invalid_visibility(self, client: AsyncClient, auth_headers):
        """Visibility không hợp lệ → 422."""
        resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "Bad Vis",
            "visibility": "invalid_value",
        }, headers=auth_headers)
        assert resp.status_code == 422

    async def test_get_nonexistent_kb(self, client: AsyncClient, auth_headers):
        """GET KB không tồn tại → 404."""
        fake_id = str(uuid.uuid4())
        resp = await client.get(f"/api/v1/knowledge-bases/{fake_id}", headers=auth_headers)
        assert resp.status_code == 404
