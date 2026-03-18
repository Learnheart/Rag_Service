"""E2E Error Scenarios — Systematic negative testing across all endpoints.

Kiểm tra hệ thống xử lý lỗi đúng cách:
  - 401: Unauthorized (thiếu/sai token)
  - 403: Forbidden (không đủ quyền)
  - 404: Not Found (resource không tồn tại)
  - 409: Conflict (duplicate)
  - 422: Validation Error (dữ liệu sai format)
"""

import uuid

import pytest
from httpx import AsyncClient

from tests.e2e.conftest import make_test_file


@pytest.mark.e2e
class TestUnauthorized401:
    """Tất cả endpoint cần auth → 401/403 khi không có token."""

    PROTECTED_ENDPOINTS = [
        ("GET", "/api/v1/auth/me"),
        ("POST", "/api/v1/knowledge-bases"),
        ("GET", "/api/v1/knowledge-bases"),
    ]

    @pytest.mark.parametrize("method,path", PROTECTED_ENDPOINTS)
    async def test_protected_endpoint_without_token(
        self, client: AsyncClient, method: str, path: str
    ):
        """Endpoint cần auth → 401/403 nếu không có token."""
        if method == "GET":
            resp = await client.get(path)
        else:
            resp = await client.post(path, json={})
        assert resp.status_code in (401, 403), (
            f"{method} {path} returned {resp.status_code}, expected 401 or 403"
        )

    async def test_expired_token_format(self, client: AsyncClient):
        """Token bị chỉnh sửa → 401/403."""
        resp = await client.get("/api/v1/auth/me", headers={
            "Authorization": "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.invalid.payload",
        })
        assert resp.status_code in (401, 403)


@pytest.mark.e2e
class TestNotFound404:
    """Các resource không tồn tại → 404."""

    async def test_kb_not_found(self, client: AsyncClient, auth_headers):
        resp = await client.get(
            f"/api/v1/knowledge-bases/{uuid.uuid4()}", headers=auth_headers
        )
        assert resp.status_code == 404

    async def test_document_not_found(self, client: AsyncClient, auth_headers):
        resp = await client.get(
            "/api/v1/documents/nonexistent_id", headers=auth_headers
        )
        assert resp.status_code == 404

    async def test_delete_nonexistent_kb(self, client: AsyncClient, auth_headers):
        resp = await client.delete(
            f"/api/v1/knowledge-bases/{uuid.uuid4()}", headers=auth_headers
        )
        assert resp.status_code == 404

    async def test_delete_nonexistent_document(self, client: AsyncClient, auth_headers):
        resp = await client.delete(
            "/api/v1/documents/nonexistent_id", headers=auth_headers
        )
        assert resp.status_code == 404

    async def test_upload_to_nonexistent_kb(self, client: AsyncClient, auth_headers):
        file_tuple = make_test_file()
        resp = await client.post(
            f"/api/v1/knowledge-bases/{uuid.uuid4()}/documents/upload",
            files={"files": file_tuple},
            data={"conflict_strategy": "skip"},
            headers=auth_headers,
        )
        assert resp.status_code == 404

    async def test_query_nonexistent_kb(self, client: AsyncClient, auth_headers):
        resp = await client.post(
            f"/api/v1/knowledge-bases/{uuid.uuid4()}/query",
            json={"query": "test"},
            headers=auth_headers,
        )
        assert resp.status_code == 404


@pytest.mark.e2e
class TestConflict409:
    """Duplicate/conflict scenarios → 409."""

    async def test_register_duplicate_email(self, client: AsyncClient, user_a):
        """Email đã tồn tại → 409."""
        user_data, _, _ = user_a
        resp = await client.post("/api/v1/auth/register", json={
            "email": user_data["email"],
            "password": "AnotherP@ss123",
            "display_name": "Duplicate User",
        })
        assert resp.status_code == 409


@pytest.mark.e2e
class TestValidation422:
    """Dữ liệu đầu vào sai format → 422."""

    async def test_register_missing_email(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "password": "Test@12345",
            "display_name": "No Email",
        })
        assert resp.status_code == 422

    async def test_register_missing_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "nopass@test.com",
            "display_name": "No Pass",
        })
        assert resp.status_code == 422

    async def test_create_kb_invalid_classification(self, client: AsyncClient, auth_headers):
        resp = await client.post("/api/v1/knowledge-bases", json={
            "name": "Bad Classification",
            "classification": "TOP_SECRET",
        }, headers=auth_headers)
        assert resp.status_code == 422

    async def test_query_empty_string(self, client: AsyncClient, auth_headers, kb_of_user_a):
        """Query string rỗng → 422."""
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/query",
            json={"query": ""},
            headers=auth_headers,
        )
        assert resp.status_code == 422

    async def test_share_kb_invalid_target_type(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """target_type không hợp lệ → 422."""
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={
                "target_type": "organization",
                "target_id": str(uuid.uuid4()),
                "permission_level": "query",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    async def test_share_kb_invalid_permission_level(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """permission_level không hợp lệ → 422."""
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={
                "target_type": "user",
                "target_id": str(uuid.uuid4()),
                "permission_level": "superadmin",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 422

    async def test_login_missing_fields(self, client: AsyncClient):
        """Login thiếu email → 422."""
        resp = await client.post("/api/v1/auth/login", json={
            "password": "something",
        })
        assert resp.status_code == 422


@pytest.mark.e2e
class TestErrorResponseFormat:
    """Verify error responses có format chuẩn."""

    async def test_validation_error_has_standard_format(self, client: AsyncClient):
        """422 response có error_code, message, details."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "not-valid",
            "password": "short",
            "display_name": "",
        })
        assert resp.status_code == 422
        data = resp.json()
        assert "error_code" in data
        assert data["error_code"] == "VALIDATION_ERROR"
        assert "message" in data

    async def test_not_found_error_has_standard_format(
        self, client: AsyncClient, auth_headers
    ):
        """404 response có error_code, message."""
        resp = await client.get(
            f"/api/v1/knowledge-bases/{uuid.uuid4()}", headers=auth_headers
        )
        assert resp.status_code == 404
        data = resp.json()
        detail = data.get("detail", data)
        assert "error_code" in detail or "error_code" in data

    async def test_correlation_id_in_error_response(self, client: AsyncClient):
        """Error response có correlation_id."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "bad",
            "password": "x",
            "display_name": "",
        })
        data = resp.json()
        # correlation_id có thể ở top-level hoặc trong response headers
        has_correlation = (
            "correlation_id" in data
            or "x-correlation-id" in resp.headers
            or "X-Correlation-ID" in resp.headers
        )
        assert has_correlation, "Missing correlation_id in error response"
