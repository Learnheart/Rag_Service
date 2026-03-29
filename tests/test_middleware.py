"""Tests cho Correlation ID middleware, structured logging, và rate limiter."""

import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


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


# --- Correlation ID Tests ---

@pytest.mark.asyncio
async def test_correlation_id_generated_when_absent(client: AsyncClient):
    """Response phải có X-Correlation-ID header khi request không gửi."""
    resp = await client.get("/health")
    cid = resp.headers.get("x-correlation-id")
    assert cid is not None
    # Phải là UUID hợp lệ
    uuid.UUID(cid)


@pytest.mark.asyncio
async def test_correlation_id_echoed_back(client: AsyncClient):
    """Khi gửi X-Correlation-ID, server phải echo lại cùng giá trị."""
    test_cid = str(uuid.uuid4())
    resp = await client.get("/health", headers={"X-Correlation-ID": test_cid})
    assert resp.headers.get("x-correlation-id") == test_cid


@pytest.mark.asyncio
async def test_invalid_correlation_id_replaced(client: AsyncClient):
    """UUID không hợp lệ phải được thay thế bằng UUID mới."""
    resp = await client.get("/health", headers={"X-Correlation-ID": "not-a-uuid"})
    cid = resp.headers.get("x-correlation-id")
    assert cid is not None
    assert cid != "not-a-uuid"
    uuid.UUID(cid)  # Phải là UUID hợp lệ


@pytest.mark.asyncio
async def test_correlation_id_in_error_response(client: AsyncClient):
    """Error response phải chứa correlation_id."""
    # Gửi request không có auth token → validation error hoặc 401
    resp = await client.get("/api/v1/knowledge-bases")
    assert resp.headers.get("x-correlation-id") is not None


# --- Rate Limiter Unit Tests ---

def test_rate_limiter_check_and_exceed():
    """Rate limiter phải block sau khi vượt limit."""
    from app.core.rate_limiter import check_rate_limit, reset_rate_limit, RateLimitExceeded

    user_id = "test-rate-user"
    action = "test_action"
    reset_rate_limit(user_id, action)

    # Cho phép 3 requests
    for _ in range(3):
        check_rate_limit(user_id, action, limit=3, window_seconds=60)

    # Request thứ 4 phải bị block
    with pytest.raises(RateLimitExceeded):
        check_rate_limit(user_id, action, limit=3, window_seconds=60)

    reset_rate_limit(user_id, action)


def test_rate_limit_info():
    """get_rate_limit_info phải trả đúng remaining count."""
    from app.core.rate_limiter import check_rate_limit, get_rate_limit_info, reset_rate_limit, clear_all_rate_limits

    clear_all_rate_limits()
    user_id = "test-info-user"

    # Trước khi dùng
    info = get_rate_limit_info(user_id, "query")
    assert info["remaining"] == info["limit"]

    # Sau 1 request
    check_rate_limit(user_id, "query")
    info = get_rate_limit_info(user_id, "query")
    assert info["remaining"] == info["limit"] - 1

    clear_all_rate_limits()


def test_action_for_path_mapping():
    """get_action_for_path phải map đúng path → action."""
    from app.core.rate_limiter import get_action_for_path

    assert get_action_for_path("POST", "/api/v1/knowledge-bases/123/query") == "query"
    assert get_action_for_path("POST", "/api/v1/knowledge-bases/123/documents/upload") == "upload"
    assert get_action_for_path("POST", "/api/v1/auth/login") == "login"
    assert get_action_for_path("GET", "/api/v1/knowledge-bases") is None
    assert get_action_for_path("GET", "/health") is None
