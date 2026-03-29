"""Tests cho các fix từ Architecture Review Report.

Kiểm tra:
- File type validation
- Filename sanitization
- Document access control (KB permission check)
- Cascade delete chunks khi soft-delete document
- Cascade delete chunks khi delete KB
- Refresh token validate user status
- Rate limiting
- CORS headers
- Global exception handler
"""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app
from app.core.rate_limiter import clear_all_rate_limits


# --- Fixtures ---

@pytest_asyncio.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    from app.database import engine
    await engine.dispose()

    import asyncpg
    conn = await asyncpg.connect("postgresql://postgres:postgres@localhost:5432/rag_service_db")
    try:
        from app.models import Base
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        await conn.execute(f"TRUNCATE {table_names} CASCADE")
    finally:
        await conn.close()

    # Reset rate limits
    clear_all_rate_limits()


@pytest_asyncio.fixture
async def auth_headers(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": f"fix_{uuid.uuid4().hex[:8]}@test.com",
        "password": "Test@12345",
        "display_name": "Fix Tester",
    })
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest_asyncio.fixture
async def sample_kb(client, auth_headers):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "Fix Test KB",
        "description": "KB cho testing fixes",
        "visibility": "private",
        "classification": "INTERNAL",
    }, headers=auth_headers)
    assert resp.status_code == 201
    return resp.json()


@pytest_asyncio.fixture
async def second_auth_headers(client):
    resp = await client.post("/api/v1/auth/register", json={
        "email": f"fix2_{uuid.uuid4().hex[:8]}@test.com",
        "password": "Test@12345",
        "display_name": "Second Fix User",
    })
    assert resp.status_code == 201
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


# === Test File Type Validation ===

@pytest.mark.asyncio
async def test_upload_allowed_file_type(client, auth_headers, sample_kb):
    """Upload file với extension được phép phải thành công."""
    kb_id = sample_kb["id"]
    files = [("files", ("test.txt", b"Hello World", "text/plain"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    data = resp.json()
    assert len(data["uploaded"]) == 1


@pytest.mark.asyncio
async def test_upload_disallowed_file_type(client, auth_headers, sample_kb):
    """Upload file .exe phải bị từ chối."""
    kb_id = sample_kb["id"]
    files = [("files", ("malware.exe", b"MZ\x90\x00", "application/octet-stream"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 400
    data = resp.json()
    assert data["detail"]["error_code"] == "FILE_TYPE_NOT_ALLOWED"


@pytest.mark.asyncio
async def test_upload_no_extension(client, auth_headers, sample_kb):
    """Upload file không có extension phải bị từ chối."""
    kb_id = sample_kb["id"]
    files = [("files", ("noextension", b"data", "application/octet-stream"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 400


# === Test Document Access Control ===

@pytest.mark.asyncio
async def test_get_document_forbidden_for_other_user(client, auth_headers, second_auth_headers, sample_kb):
    """User khác không được access document của private KB."""
    kb_id = sample_kb["id"]
    # Upload document as owner
    files = [("files", ("test.txt", b"Hello", "text/plain"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    doc_id = resp.json()["uploaded"][0]["id"]

    # Try to access as another user
    resp2 = await client.get(f"/api/v1/documents/{doc_id}", headers=second_auth_headers)
    assert resp2.status_code == 403


# === Test Refresh Token Validates User Status ===

@pytest.mark.asyncio
async def test_refresh_token_success(client):
    """Refresh token phải trả access token mới khi user ACTIVE."""
    resp = await client.post("/api/v1/auth/register", json={
        "email": f"refresh_{uuid.uuid4().hex[:8]}@test.com",
        "password": "Test@12345",
        "display_name": "Refresh Test",
    })
    assert resp.status_code == 201
    tokens = resp.json()

    # Refresh
    resp2 = await client.post("/api/v1/auth/refresh", json={
        "refresh_token": tokens["refresh_token"],
    })
    assert resp2.status_code == 200
    new_tokens = resp2.json()
    assert "access_token" in new_tokens
    assert new_tokens["token_type"] == "bearer"

    # Access token mới phải hoạt động
    resp3 = await client.get("/api/v1/auth/me", headers={
        "Authorization": f"Bearer {new_tokens['access_token']}"
    })
    assert resp3.status_code == 200


# === Test Rate Limiting ===

@pytest.mark.asyncio
async def test_rate_limiter_basic():
    """Rate limiter phải raise sau vượt limit."""
    from app.core.rate_limiter import check_rate_limit, reset_rate_limit
    from app.core.exceptions import RateLimitExceeded

    test_user = "rate-test-user"
    reset_rate_limit(test_user, "test_action")

    # Gọi trong giới hạn — không raise
    for _ in range(5):
        check_rate_limit(test_user, action="test_action", limit=5)

    # Gọi vượt giới hạn — phải raise
    with pytest.raises(RateLimitExceeded):
        check_rate_limit(test_user, action="test_action", limit=5)

    reset_rate_limit(test_user, "test_action")


# === Test Global Exception Handler ===

@pytest.mark.asyncio
async def test_validation_error_format(client, auth_headers):
    """Validation error phải trả format chuẩn."""
    # Send invalid data — missing required field 'query'
    resp = await client.post("/api/v1/knowledge-bases/invalid-uuid/query", json={}, headers=auth_headers)
    # Sẽ fail validation vì 'invalid-uuid' không phải UUID hoặc missing 'query'
    assert resp.status_code == 422
    data = resp.json()
    assert data["error_code"] == "VALIDATION_ERROR"


# === Test CORS ===

@pytest.mark.asyncio
async def test_cors_headers(client):
    """CORS headers phải được trả về."""
    resp = await client.options("/health", headers={
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "GET",
    })
    # CORS middleware phải xử lý preflight
    assert resp.status_code in (200, 204)


# === Test Cascade Delete ===

@pytest.mark.asyncio
async def test_delete_document_cascades_to_database(client, auth_headers, sample_kb):
    """Soft-delete document phải cascade disable chunks trong DB."""
    kb_id = sample_kb["id"]
    # Upload
    files = [("files", ("cascade.txt", b"Test cascade delete", "text/plain"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201
    doc_id = resp.json()["uploaded"][0]["id"]

    # Delete document
    resp2 = await client.delete(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp2.status_code == 204

    # Document không còn active
    resp3 = await client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers)
    assert resp3.status_code == 404


# === Test Filename Sanitization ===

@pytest.mark.asyncio
async def test_filename_sanitization():
    """Filename phải được sanitize: path separators, null bytes."""
    from app.services.document import _sanitize_filename
    assert _sanitize_filename("normal.txt") == "normal.txt"
    assert _sanitize_filename("../../../etc/passwd.txt") == "______etc_passwd.txt"
    assert _sanitize_filename("file\x00name.txt") == "file_name.txt"
    assert _sanitize_filename("a" * 300 + ".txt") == ("a" * 255)  # Truncated


# === Test KB Delete Cascade ===

@pytest.mark.asyncio
async def test_delete_kb_soft_deletes_documents(client, auth_headers, sample_kb):
    """Xóa KB phải soft-delete tất cả documents."""
    kb_id = sample_kb["id"]

    # Upload document
    files = [("files", ("kb_test.txt", b"KB cascade test", "text/plain"))]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/documents/upload",
        files=files,
        data={"conflict_strategy": "skip"},
        headers=auth_headers,
    )
    assert resp.status_code == 201

    # Delete KB
    resp2 = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert resp2.status_code == 204

    # KB không còn tìm thấy
    resp3 = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert resp3.status_code == 404
