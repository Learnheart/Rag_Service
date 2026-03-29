"""E2E Test Fixtures — Shared setup cho toàn bộ E2E test suite.

Sử dụng ASGITransport để test full stack in-process:
FastAPI → Middleware → Router → Service → SQLAlchemy → PostgreSQL
"""

import io
import uuid

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.models import Base

# ── DB cleanup ──────────────────────────────────────────────────────────
_table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
_truncate_sql = f"TRUNCATE {_table_names} CASCADE"
_pg_dsn = "postgresql://postgres:postgres@localhost:5432/rag_service_db"


@pytest_asyncio.fixture
async def client():
    """HTTP client cho E2E tests — cleanup DB sau mỗi test."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    from app.database import engine
    await engine.dispose()

    conn = await asyncpg.connect(_pg_dsn)
    try:
        await conn.execute(_truncate_sql)
    finally:
        await conn.close()


# ── Auth helpers ────────────────────────────────────────────────────────

def _make_user_data(prefix: str = "e2e") -> dict:
    """Tạo user data unique cho mỗi test."""
    unique = uuid.uuid4().hex[:8]
    return {
        "email": f"{prefix}_{unique}@test.com",
        "password": "E2eTest@12345",
        "display_name": f"{prefix.upper()} User {unique}",
    }


@pytest_asyncio.fixture
async def user_a(client: AsyncClient):
    """User A — đăng ký + trả về (data, tokens, headers)."""
    data = _make_user_data("user_a")
    resp = await client.post("/api/v1/auth/register", json=data)
    assert resp.status_code == 201, f"Register user_a failed: {resp.text}"
    tokens = resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return data, tokens, headers


@pytest_asyncio.fixture
async def user_b(client: AsyncClient):
    """User B — đăng ký + trả về (data, tokens, headers)."""
    data = _make_user_data("user_b")
    resp = await client.post("/api/v1/auth/register", json=data)
    assert resp.status_code == 201, f"Register user_b failed: {resp.text}"
    tokens = resp.json()
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    return data, tokens, headers


@pytest_asyncio.fixture
async def auth_headers(user_a):
    """Shortcut: headers của user_a."""
    _, _, headers = user_a
    return headers


@pytest_asyncio.fixture
async def kb_of_user_a(client: AsyncClient, user_a):
    """Tạo 1 KB cho user_a, trả về KB response dict."""
    _, _, headers = user_a
    resp = await client.post(
        "/api/v1/knowledge-bases",
        json={
            "name": f"E2E KB {uuid.uuid4().hex[:6]}",
            "description": "KB cho E2E testing",
            "visibility": "private",
            "classification": "INTERNAL",
        },
        headers=headers,
    )
    assert resp.status_code == 201, f"Create KB failed: {resp.text}"
    return resp.json()


# ── File upload helpers ─────────────────────────────────────────────────

def make_test_file(
    filename: str = "test_document.txt",
    content: str = "Đây là nội dung file test cho E2E testing.",
    content_type: str = "text/plain",
) -> tuple:
    """Trả về tuple (filename, file_obj, content_type) cho multipart upload."""
    return (filename, io.BytesIO(content.encode("utf-8")), content_type)


@pytest_asyncio.fixture
async def uploaded_doc(client: AsyncClient, user_a, kb_of_user_a):
    """Upload 1 document vào KB, trả về (doc_response, kb_data, headers)."""
    _, _, headers = user_a
    kb_id = kb_of_user_a["id"]
    file_tuple = make_test_file()
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files={"files": file_tuple},
        data={"conflict_strategy": "skip"},
        headers=headers,
    )
    assert resp.status_code == 201, f"Upload failed: {resp.text}"
    data = resp.json()
    assert len(data["uploaded"]) == 1, f"Expected 1 uploaded doc, got {len(data['uploaded'])}"
    return data["uploaded"][0], kb_of_user_a, headers
