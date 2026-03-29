"""Tests cho KB Sharing & Permission APIs."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models import Base

_pg_dsn = "postgresql://postgres:postgres@localhost:5432/rag_service_db"


@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    from app.database import engine
    await engine.dispose()
    import asyncpg
    conn = await asyncpg.connect(_pg_dsn)
    try:
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        await conn.execute(f"TRUNCATE {table_names} CASCADE")
    finally:
        await conn.close()


async def _register(client, email=None):
    """Helper: đăng ký user, trả (user_data, tokens, headers)."""
    email = email or f"user_{uuid.uuid4().hex[:8]}@test.com"
    data = {"email": email, "password": "Test@12345", "display_name": "Test"}
    resp = await client.post("/api/v1/auth/register", json=data)
    assert resp.status_code == 201
    tokens = resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return data, tokens, headers


async def _create_kb(client, headers, name="Test KB"):
    resp = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": name, "visibility": "private"},
        headers=headers,
    )
    assert resp.status_code == 201
    return resp.json()


async def _get_user_id(client, headers):
    resp = await client.get("/api/v1/auth/me", headers=headers)
    return resp.json()["id"]


# --- Share KB Tests ---

@pytest.mark.asyncio
async def test_share_kb_success(client: AsyncClient):
    """Owner có thể share KB cho user khác."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    user2_id = await _get_user_id(client, h2)

    kb = await _create_kb(client, h1)
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "query"},
        headers=h1,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["target_id"] == user2_id
    assert data["permission_level"] == "query"


@pytest.mark.asyncio
async def test_shared_user_can_access_private_kb(client: AsyncClient):
    """User được share có thể truy cập private KB."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    user2_id = await _get_user_id(client, h2)

    kb = await _create_kb(client, h1)

    # Trước khi share: user2 không thấy
    resp = await client.get(f"/api/v1/knowledge-bases/{kb['id']}", headers=h2)
    assert resp.status_code == 403

    # Share
    await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "query"},
        headers=h1,
    )

    # Sau khi share: user2 thấy được
    resp = await client.get(f"/api/v1/knowledge-bases/{kb['id']}", headers=h2)
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_share_kb_to_self_rejected(client: AsyncClient):
    """Không thể share KB cho chính mình."""
    _, _, h1 = await _register(client)
    user1_id = await _get_user_id(client, h1)

    kb = await _create_kb(client, h1)
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user1_id, "permission_level": "query"},
        headers=h1,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_share_kb_duplicate_rejected(client: AsyncClient):
    """Không thể share KB 2 lần cho cùng 1 user."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    user2_id = await _get_user_id(client, h2)

    kb = await _create_kb(client, h1)
    # Lần 1: OK
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "query"},
        headers=h1,
    )
    assert resp.status_code == 201

    # Lần 2: Conflict
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "write"},
        headers=h1,
    )
    assert resp.status_code == 409


@pytest.mark.asyncio
async def test_share_kb_non_owner_forbidden(client: AsyncClient):
    """User không phải owner không thể share KB."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    _, _, h3 = await _register(client)
    user3_id = await _get_user_id(client, h3)

    kb = await _create_kb(client, h1)
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user3_id, "permission_level": "query"},
        headers=h2,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_share_kb_nonexistent_target(client: AsyncClient):
    """Share cho user không tồn tại trả 404."""
    _, _, h1 = await _register(client)
    kb = await _create_kb(client, h1)

    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": str(uuid.uuid4()), "permission_level": "query"},
        headers=h1,
    )
    assert resp.status_code == 404


# --- Revoke Share Tests ---

@pytest.mark.asyncio
async def test_revoke_share_success(client: AsyncClient):
    """Owner có thể thu hồi quyền chia sẻ."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    user2_id = await _get_user_id(client, h2)

    kb = await _create_kb(client, h1)

    # Share
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "query"},
        headers=h1,
    )
    share_id = resp.json()["id"]

    # User2 có quyền
    resp = await client.get(f"/api/v1/knowledge-bases/{kb['id']}", headers=h2)
    assert resp.status_code == 200

    # Revoke
    resp = await client.delete(
        f"/api/v1/knowledge-bases/{kb['id']}/share/{share_id}",
        headers=h1,
    )
    assert resp.status_code == 204

    # User2 mất quyền
    resp = await client.get(f"/api/v1/knowledge-bases/{kb['id']}", headers=h2)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_revoke_nonexistent_share(client: AsyncClient):
    """Revoke share không tồn tại trả 404."""
    _, _, h1 = await _register(client)
    kb = await _create_kb(client, h1)

    resp = await client.delete(
        f"/api/v1/knowledge-bases/{kb['id']}/share/{uuid.uuid4()}",
        headers=h1,
    )
    assert resp.status_code == 404


# --- List Permissions Tests ---

@pytest.mark.asyncio
async def test_list_permissions_empty(client: AsyncClient):
    """KB mới chưa share sẽ có 0 permissions."""
    _, _, h1 = await _register(client)
    kb = await _create_kb(client, h1)

    resp = await client.get(
        f"/api/v1/knowledge-bases/{kb['id']}/permissions",
        headers=h1,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 0
    assert data["items"] == []


@pytest.mark.asyncio
async def test_list_permissions_after_share(client: AsyncClient):
    """Sau khi share, list permissions trả đúng entries."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)
    user2_id = await _get_user_id(client, h2)

    kb = await _create_kb(client, h1)
    await client.post(
        f"/api/v1/knowledge-bases/{kb['id']}/share",
        json={"target_type": "user", "target_id": user2_id, "permission_level": "write"},
        headers=h1,
    )

    resp = await client.get(
        f"/api/v1/knowledge-bases/{kb['id']}/permissions",
        headers=h1,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["target_id"] == user2_id
    assert data["items"][0]["permission_level"] == "write"


@pytest.mark.asyncio
async def test_list_permissions_non_owner_forbidden(client: AsyncClient):
    """User không phải owner không xem được permissions."""
    _, _, h1 = await _register(client)
    _, _, h2 = await _register(client)

    kb = await _create_kb(client, h1)
    resp = await client.get(
        f"/api/v1/knowledge-bases/{kb['id']}/permissions",
        headers=h2,
    )
    assert resp.status_code == 403
