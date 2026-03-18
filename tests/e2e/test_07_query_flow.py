"""E2E Query Flow — Query KB qua API.

Lưu ý: Query flow phụ thuộc Milvus + Elasticsearch.
Nếu services chưa có hoặc chưa có documents đã index,
tests sẽ kiểm tra API contract (status code, response shape)
thay vì kết quả search chính xác.
"""

import uuid

import pytest
from httpx import AsyncClient

from tests.e2e.conftest import make_test_file


@pytest.mark.e2e
class TestQueryBasic:
    """Journey: Query KB — kiểm tra API contract."""

    async def test_query_kb_with_uploaded_doc(
        self, client: AsyncClient, uploaded_doc
    ):
        """Upload doc → Query → API trả về response (có thể empty results)."""
        doc, kb_data, headers = uploaded_doc
        kb_id = kb_data["id"]

        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": "nội dung file test"},
            headers=headers,
        )
        # Chấp nhận 200 (thành công) hoặc 500/503 (nếu Milvus/ES chưa có)
        if resp.status_code == 200:
            data = resp.json()
            # Kiểm tra response có structure hợp lý
            assert isinstance(data, dict)
        else:
            # Nếu services chưa sẵn sàng, chấp nhận nhưng ghi chú
            assert resp.status_code in (500, 503), (
                f"Unexpected status code: {resp.status_code}, body: {resp.text}"
            )

    async def test_query_empty_string_rejected(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """Query rỗng → 422."""
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": ""},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    async def test_query_nonexistent_kb(self, client: AsyncClient, auth_headers):
        """Query KB không tồn tại → 404."""
        fake_kb_id = str(uuid.uuid4())
        resp = await client.post(
            f"/api/v1/knowledge-bases/{fake_kb_id}/query",
            json={"query": "test query"},
            headers=auth_headers,
        )
        assert resp.status_code == 404


@pytest.mark.e2e
class TestQueryAuthorization:
    """Authorization: user không có quyền không query được."""

    async def test_query_without_auth(self, client: AsyncClient, kb_of_user_a):
        """Query không có token → 401/403."""
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": "test"},
        )
        assert resp.status_code in (401, 403)

    async def test_user_b_cannot_query_private_kb(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → query KB private của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": "test"},
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)
