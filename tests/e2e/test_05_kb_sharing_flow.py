"""E2E KB Sharing Flow — Share → Permissions → Revoke + cross-user access.

Journeys:
  1. User A share KB cho User B → User B truy cập được
  2. List permissions → thấy share entry
  3. Revoke share → User B mất quyền
  4. Negative: share cho chính mình, share KB không phải owner
"""

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.e2e
class TestKBShareAndAccess:
    """Journey: Share KB → User B có quyền truy cập."""

    async def test_share_kb_with_user_b(
        self, client: AsyncClient, user_a, user_b, kb_of_user_a
    ):
        """POST /knowledge-bases/{id}/share → 201."""
        _, _, headers_a = user_a
        user_b_data, tokens_b, _ = user_b
        kb_id = kb_of_user_a["id"]

        # Lấy user_b id
        me_resp = await client.get("/api/v1/auth/me", headers={
            "Authorization": f"Bearer {tokens_b['access_token']}",
        })
        user_b_id = me_resp.json()["id"]

        # Share KB cho user_b
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={
                "target_type": "user",
                "target_id": user_b_id,
                "permission_level": "query",
            },
            headers=headers_a,
        )
        assert resp.status_code == 201
        share_data = resp.json()
        assert share_data["target_id"] == user_b_id
        assert share_data["permission_level"] == "query"
        assert share_data["kb_id"] == kb_id

    async def test_shared_user_can_access_kb(
        self, client: AsyncClient, user_a, user_b, kb_of_user_a
    ):
        """Share → User B GET KB → 200."""
        _, _, headers_a = user_a
        _, tokens_b, headers_b = user_b
        kb_id = kb_of_user_a["id"]

        # Lấy user_b id
        me_resp = await client.get("/api/v1/auth/me", headers=headers_b)
        user_b_id = me_resp.json()["id"]

        # Share
        await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={"target_type": "user", "target_id": user_b_id, "permission_level": "query"},
            headers=headers_a,
        )

        # User B truy cập KB
        resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b)
        assert resp.status_code == 200
        assert resp.json()["id"] == kb_id


@pytest.mark.e2e
class TestKBPermissions:
    """Journey: List permissions."""

    async def test_list_permissions_after_share(
        self, client: AsyncClient, user_a, user_b, kb_of_user_a
    ):
        """Share → List permissions → có entry."""
        _, _, headers_a = user_a
        _, tokens_b, headers_b = user_b
        kb_id = kb_of_user_a["id"]

        # Lấy user_b id
        me_resp = await client.get("/api/v1/auth/me", headers=headers_b)
        user_b_id = me_resp.json()["id"]

        # Share
        await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={"target_type": "user", "target_id": user_b_id, "permission_level": "write"},
            headers=headers_a,
        )

        # List permissions
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/permissions",
            headers=headers_a,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 1
        target_ids = [p["target_id"] for p in data["items"]]
        assert user_b_id in target_ids

    async def test_list_permissions_empty_kb(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """KB chưa share → permissions empty."""
        kb_id = kb_of_user_a["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/permissions",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["total"] == 0


@pytest.mark.e2e
class TestKBRevokeShare:
    """Journey: Share → Revoke → User mất quyền."""

    async def test_revoke_share(
        self, client: AsyncClient, user_a, user_b, kb_of_user_a
    ):
        """Share → Revoke → 204."""
        _, _, headers_a = user_a
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]

        # Lấy user_b id
        me_resp = await client.get("/api/v1/auth/me", headers=headers_b)
        user_b_id = me_resp.json()["id"]

        # Share
        share_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={"target_type": "user", "target_id": user_b_id, "permission_level": "query"},
            headers=headers_a,
        )
        share_id = share_resp.json()["id"]

        # Revoke
        revoke_resp = await client.delete(
            f"/api/v1/knowledge-bases/{kb_id}/share/{share_id}",
            headers=headers_a,
        )
        assert revoke_resp.status_code == 204

    async def test_revoked_user_loses_access(
        self, client: AsyncClient, user_a, user_b, kb_of_user_a
    ):
        """Share → Revoke → User B không truy cập KB được nữa."""
        _, _, headers_a = user_a
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]

        # Lấy user_b id
        me_resp = await client.get("/api/v1/auth/me", headers=headers_b)
        user_b_id = me_resp.json()["id"]

        # Share
        share_resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={"target_type": "user", "target_id": user_b_id, "permission_level": "query"},
            headers=headers_a,
        )
        share_id = share_resp.json()["id"]

        # Verify access
        assert (await client.get(
            f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b
        )).status_code == 200

        # Revoke
        await client.delete(
            f"/api/v1/knowledge-bases/{kb_id}/share/{share_id}",
            headers=headers_a,
        )

        # Verify NO access
        resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=headers_b)
        assert resp.status_code in (403, 404)


@pytest.mark.e2e
class TestKBShareNegative:
    """Negative scenarios cho sharing."""

    async def test_non_owner_cannot_share(
        self, client: AsyncClient, user_b, kb_of_user_a
    ):
        """User B (non-owner) → share KB của A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.post(
            f"/api/v1/knowledge-bases/{kb_id}/share",
            json={
                "target_type": "user",
                "target_id": str(uuid.uuid4()),
                "permission_level": "query",
            },
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)

    async def test_share_nonexistent_kb(self, client: AsyncClient, auth_headers):
        """Share KB không tồn tại → 404."""
        fake_kb_id = str(uuid.uuid4())
        resp = await client.post(
            f"/api/v1/knowledge-bases/{fake_kb_id}/share",
            json={
                "target_type": "user",
                "target_id": str(uuid.uuid4()),
                "permission_level": "query",
            },
            headers=auth_headers,
        )
        assert resp.status_code == 404
