import uuid

import asyncpg
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models import Base

# Tạo TRUNCATE statement 1 lần
_table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
_truncate_sql = f"TRUNCATE {_table_names} CASCADE"
_pg_dsn = "postgresql://postgres:postgres@localhost:5432/rag_service_db"


@pytest_asyncio.fixture
async def client():
    """HTTP client test — dispose pool + cleanup DB sau mỗi test."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    # Dispose SQLAlchemy pool để giải phóng connections
    from app.database import engine
    await engine.dispose()

    # Cleanup DB bằng asyncpg trực tiếp
    conn = await asyncpg.connect(_pg_dsn)
    try:
        await conn.execute(_truncate_sql)
    finally:
        await conn.close()


# --- Helper fixtures ---

@pytest_asyncio.fixture
async def registered_user(client: AsyncClient):
    user_data = {
        "email": f"user_{uuid.uuid4().hex[:8]}@test.com",
        "password": "Test@12345",
        "display_name": "Test User",
    }
    resp = await client.post("/api/v1/auth/register", json=user_data)
    assert resp.status_code == 201, f"Register failed: {resp.text}"
    return user_data, resp.json()


@pytest_asyncio.fixture
async def auth_headers(registered_user):
    _, tokens = registered_user
    return {"Authorization": f"Bearer {tokens['access_token']}"}


@pytest_asyncio.fixture
async def second_user(client: AsyncClient):
    user_data = {
        "email": f"user2_{uuid.uuid4().hex[:8]}@test.com",
        "password": "Test@12345",
        "display_name": "Second User",
    }
    resp = await client.post("/api/v1/auth/register", json=user_data)
    assert resp.status_code == 201, f"Register user2 failed: {resp.text}"
    tokens = resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return user_data, tokens, headers


@pytest_asyncio.fixture
async def sample_kb(client: AsyncClient, auth_headers: dict):
    resp = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": "Test KB", "description": "Mô tả test", "visibility": "private", "classification": "INTERNAL"},
        headers=auth_headers,
    )
    assert resp.status_code == 201, f"Create KB failed: {resp.text}"
    return resp.json()
