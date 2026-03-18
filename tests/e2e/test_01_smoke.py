"""E2E Smoke Tests — Kiểm tra hệ thống có sống không.

P0: Phải pass trước khi chạy bất kỳ test nào khác.
"""

import pytest
from httpx import AsyncClient


@pytest.mark.e2e
class TestSmoke:
    """Smoke tests — kiểm tra hệ thống cơ bản."""

    async def test_health_check_returns_healthy(self, client: AsyncClient):
        """GET /health → 200, status=healthy."""
        resp = await client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"
        assert "version" in data

    async def test_openapi_docs_accessible(self, client: AsyncClient):
        """GET /docs → 200, Swagger UI accessible."""
        resp = await client.get("/docs")
        assert resp.status_code == 200
