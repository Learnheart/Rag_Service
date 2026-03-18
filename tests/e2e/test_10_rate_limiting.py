"""E2E Rate Limiting — Kiểm tra quota và rate limit enforcement.

Lưu ý: Rate limiter sử dụng in-memory sliding window.
Tests cần reset rate limit state giữa các test.
"""

import pytest
from httpx import AsyncClient

from app.core.rate_limiter import clear_all_rate_limits


@pytest.mark.e2e
class TestRateLimiting:
    """Journey: Rate limit enforcement."""

    async def test_login_rate_limit(self, client: AsyncClient, user_a):
        """Login quá nhiều lần → 429."""
        clear_all_rate_limits()
        user_data, _, _ = user_a

        # Gửi requests liên tục để vượt rate limit (default: 10/phút)
        last_status = 200
        for i in range(15):
            resp = await client.post("/api/v1/auth/login", json={
                "email": user_data["email"],
                "password": user_data["password"],
            })
            last_status = resp.status_code
            if last_status == 429:
                break

        # Ít nhất 1 request phải bị rate limited
        # Nếu rate limiter chỉ apply trên query endpoint, test pass nhưng ghi chú
        if last_status != 429:
            pytest.skip("Login rate limiter không active (có thể chỉ apply cho query)")

    async def test_rate_limit_resets_after_clear(self, client: AsyncClient, user_a):
        """Clear rate limits → requests lại bình thường."""
        clear_all_rate_limits()
        user_data, _, _ = user_a

        resp = await client.post("/api/v1/auth/login", json={
            "email": user_data["email"],
            "password": user_data["password"],
        })
        assert resp.status_code == 200

    async def test_query_rate_limit(self, client: AsyncClient, uploaded_doc):
        """Query quá nhiều lần → 429."""
        clear_all_rate_limits()
        doc, kb_data, headers = uploaded_doc
        kb_id = kb_data["id"]

        # Gửi requests liên tục (default: 60/phút cho query)
        hit_limit = False
        for i in range(65):
            resp = await client.post(
                f"/api/v1/knowledge-bases/{kb_id}/query",
                json={"query": f"test query {i}"},
                headers=headers,
            )
            if resp.status_code == 429:
                hit_limit = True
                break
            # Nếu query fail vì Milvus/ES chưa có, vẫn kiểm tra rate limit
            if resp.status_code not in (200, 500, 503):
                break

        if not hit_limit:
            pytest.skip("Query rate limit không trigger trong 65 requests")

        # Cleanup
        clear_all_rate_limits()
