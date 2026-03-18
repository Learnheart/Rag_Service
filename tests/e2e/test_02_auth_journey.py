"""E2E Auth Journey — Toàn bộ luồng xác thực người dùng.

Journeys:
  1. Register → Login → Get Profile → Refresh Token
  2. Negative: invalid credentials, expired token, duplicate email
"""

import pytest
from httpx import AsyncClient


@pytest.mark.e2e
class TestAuthRegisterLogin:
    """Journey: Đăng ký → Đăng nhập → Lấy profile."""

    async def test_register_returns_tokens(self, client: AsyncClient):
        """POST /auth/register → 201 + access_token + refresh_token."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "newuser@test.com",
            "password": "SecureP@ss123",
            "display_name": "New User",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    async def test_login_with_registered_credentials(self, client: AsyncClient):
        """Register → Login → tokens hợp lệ."""
        # Register
        user = {"email": "login_test@test.com", "password": "SecureP@ss123", "display_name": "Login Test"}
        reg_resp = await client.post("/api/v1/auth/register", json=user)
        assert reg_resp.status_code == 201

        # Login
        login_resp = await client.post("/api/v1/auth/login", json={
            "email": user["email"],
            "password": user["password"],
        })
        assert login_resp.status_code == 200
        data = login_resp.json()
        assert "access_token" in data
        assert "refresh_token" in data

    async def test_get_profile_with_valid_token(self, client: AsyncClient, user_a):
        """GET /auth/me → 200 + user info chính xác."""
        user_data, _, headers = user_a
        resp = await client.get("/api/v1/auth/me", headers=headers)
        assert resp.status_code == 200
        data = resp.json()
        assert data["email"] == user_data["email"]
        assert data["display_name"] == user_data["display_name"]
        assert data["role"] == "user"
        assert data["status"] == "ACTIVE"

    async def test_login_then_access_profile(self, client: AsyncClient):
        """Register → Login (lấy token mới) → dùng token login để GET /me."""
        user = {"email": "flow_test@test.com", "password": "SecureP@ss123", "display_name": "Flow Test"}
        await client.post("/api/v1/auth/register", json=user)

        login_resp = await client.post("/api/v1/auth/login", json={
            "email": user["email"],
            "password": user["password"],
        })
        token = login_resp.json()["access_token"]

        me_resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == user["email"]


@pytest.mark.e2e
class TestAuthRefreshToken:
    """Journey: Refresh token flow."""

    async def test_refresh_returns_valid_access_token(self, client: AsyncClient, user_a):
        """POST /auth/refresh → 200 + access_token hợp lệ (dùng được cho /me)."""
        user_data, tokens, _ = user_a
        resp = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": tokens["refresh_token"],
        })
        assert resp.status_code == 200
        data = resp.json()
        assert "access_token" in data

        # Token mới phải dùng được
        me_resp = await client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {data['access_token']}",
        })
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == user_data["email"]

    async def test_refreshed_token_can_access_profile(self, client: AsyncClient, user_a):
        """Refresh → dùng token mới → GET /me thành công."""
        user_data, tokens, _ = user_a
        refresh_resp = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": tokens["refresh_token"],
        })
        new_token = refresh_resp.json()["access_token"]

        me_resp = await client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {new_token}",
        })
        assert me_resp.status_code == 200
        assert me_resp.json()["email"] == user_data["email"]


@pytest.mark.e2e
class TestAuthNegative:
    """Negative scenarios: credentials sai, token không hợp lệ."""

    async def test_login_wrong_password(self, client: AsyncClient, user_a):
        """Login sai password → 401."""
        user_data, _, _ = user_a
        resp = await client.post("/api/v1/auth/login", json={
            "email": user_data["email"],
            "password": "WrongPassword123!",
        })
        assert resp.status_code == 401

    async def test_login_nonexistent_email(self, client: AsyncClient):
        """Login email chưa đăng ký → 401."""
        resp = await client.post("/api/v1/auth/login", json={
            "email": "nobody@test.com",
            "password": "Whatever123!",
        })
        assert resp.status_code == 401

    async def test_register_duplicate_email(self, client: AsyncClient, user_a):
        """Register lại email đã tồn tại → 409."""
        user_data, _, _ = user_a
        resp = await client.post("/api/v1/auth/register", json={
            "email": user_data["email"],
            "password": "Another@123",
            "display_name": "Duplicate",
        })
        assert resp.status_code == 409

    async def test_access_profile_without_token(self, client: AsyncClient):
        """GET /auth/me không có token → 401/403."""
        resp = await client.get("/api/v1/auth/me")
        assert resp.status_code in (401, 403)

    async def test_access_profile_with_invalid_token(self, client: AsyncClient):
        """GET /auth/me token rác → 401/403."""
        resp = await client.get("/api/v1/auth/me", headers={
            "Authorization": "Bearer invalid.token.here",
        })
        assert resp.status_code in (401, 403)

    async def test_refresh_with_invalid_token(self, client: AsyncClient):
        """Refresh với token rác → 401."""
        resp = await client.post("/api/v1/auth/refresh", json={
            "refresh_token": "invalid.refresh.token",
        })
        assert resp.status_code == 401

    async def test_register_invalid_email_format(self, client: AsyncClient):
        """Register email sai format → 422."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "password": "SecureP@ss123",
            "display_name": "Bad Email",
        })
        assert resp.status_code == 422

    async def test_register_password_too_short(self, client: AsyncClient):
        """Register password < 8 ký tự → 422."""
        resp = await client.post("/api/v1/auth/register", json={
            "email": "short@test.com",
            "password": "short",
            "display_name": "Short Pass",
        })
        assert resp.status_code == 422
