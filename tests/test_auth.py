import pytest


# === Register ===

@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "new@test.com", "password": "12345678", "display_name": "New User"
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {"email": "dup@test.com", "password": "12345678", "display_name": "User"}
    resp = await client.post("/api/v1/auth/register", json=payload)
    assert resp.status_code == 201

    resp2 = await client.post("/api/v1/auth/register", json=payload)
    assert resp2.status_code == 409
    assert resp2.json()["detail"]["error_code"] == "EMAIL_EXISTS"


@pytest.mark.asyncio
async def test_register_short_password(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "short@test.com", "password": "123", "display_name": "User"
    })
    assert resp.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_register_invalid_email(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": "not-an-email", "password": "12345678", "display_name": "User"
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_missing_fields(client):
    resp = await client.post("/api/v1/auth/register", json={"email": "a@b.com"})
    assert resp.status_code == 422


# === Login ===

@pytest.mark.asyncio
async def test_login_success(client, registered_user):
    user_data, _ = registered_user
    resp = await client.post("/api/v1/auth/login", json={
        "email": user_data["email"], "password": user_data["password"]
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


@pytest.mark.asyncio
async def test_login_wrong_password(client, registered_user):
    user_data, _ = registered_user
    resp = await client.post("/api/v1/auth/login", json={
        "email": user_data["email"], "password": "wrongpassword"
    })
    assert resp.status_code == 401
    assert resp.json()["detail"]["error_code"] == "INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_login_nonexistent_email(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "noone@test.com", "password": "12345678"
    })
    assert resp.status_code == 401


# === Refresh Token ===

@pytest.mark.asyncio
async def test_refresh_token_success(client, registered_user):
    _, tokens = registered_user
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"]
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    # Verify token mới hợp lệ (có thể giống cũ nếu cùng giây)
    from app.core.security import decode_token
    payload = decode_token(data["access_token"])
    assert payload["type"] == "access"


@pytest.mark.asyncio
async def test_refresh_with_access_token_should_fail(client, registered_user):
    _, tokens = registered_user
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": tokens["access_token"]  # Dùng access token thay vì refresh
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_refresh_with_invalid_token(client):
    resp = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": "invalid.token.here"
    })
    assert resp.status_code == 401


# === Get Me ===

@pytest.mark.asyncio
async def test_get_me_success(client, registered_user, auth_headers):
    user_data, _ = registered_user
    resp = await client.get("/api/v1/auth/me", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == user_data["email"]
    assert data["display_name"] == user_data["display_name"]
    assert data["role"] == "user"
    assert data["status"] == "ACTIVE"


@pytest.mark.asyncio
async def test_get_me_without_token(client):
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 403  # HTTPBearer returns 403 when no credentials


@pytest.mark.asyncio
async def test_get_me_with_invalid_token(client):
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer invalid"})
    assert resp.status_code == 401
