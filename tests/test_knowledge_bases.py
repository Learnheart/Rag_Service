import pytest


# === Create KB ===

@pytest.mark.asyncio
async def test_create_kb_success(client, auth_headers):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "Finance KB", "description": "Tài liệu tài chính",
        "visibility": "private", "classification": "INTERNAL"
    }, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "Finance KB"
    assert data["visibility"] == "private"
    assert data["classification"] == "INTERNAL"
    assert data["document_count"] == 0
    assert "id" in data
    assert "owner_id" in data


@pytest.mark.asyncio
async def test_create_kb_public(client, auth_headers):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "Public KB", "visibility": "public", "classification": "PUBLIC"
    }, headers=auth_headers)
    assert resp.status_code == 201
    assert resp.json()["visibility"] == "public"
    assert resp.json()["classification"] == "PUBLIC"


@pytest.mark.asyncio
async def test_create_kb_invalid_visibility(client, auth_headers):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "Bad KB", "visibility": "invalid"
    }, headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_kb_empty_name(client, auth_headers):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "", "visibility": "private"
    }, headers=auth_headers)
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_create_kb_without_auth(client):
    resp = await client.post("/api/v1/knowledge-bases", json={
        "name": "No Auth KB", "visibility": "private"
    })
    assert resp.status_code == 403


# === List KBs ===

@pytest.mark.asyncio
async def test_list_kbs_empty(client, auth_headers):
    resp = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 0
    assert resp.json()["items"] == []


@pytest.mark.asyncio
async def test_list_kbs_with_data(client, auth_headers, sample_kb):
    resp = await client.get("/api/v1/knowledge-bases", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["items"][0]["name"] == "Test KB"


@pytest.mark.asyncio
async def test_list_kbs_pagination(client, auth_headers):
    # Tạo 3 KBs
    for i in range(3):
        await client.post("/api/v1/knowledge-bases", json={
            "name": f"KB {i}", "visibility": "private"
        }, headers=auth_headers)

    # Page 1, size 2
    resp = await client.get("/api/v1/knowledge-bases?page=1&page_size=2", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["total_pages"] == 2

    # Page 2, size 2
    resp = await client.get("/api/v1/knowledge-bases?page=2&page_size=2", headers=auth_headers)
    assert len(resp.json()["items"]) == 1


@pytest.mark.asyncio
async def test_list_kbs_user_isolation(client, auth_headers, second_user, sample_kb):
    """User 2 không thấy private KB của User 1."""
    _, _, headers2 = second_user
    resp = await client.get("/api/v1/knowledge-bases", headers=headers2)
    assert resp.status_code == 200
    assert resp.json()["total"] == 0  # Không thấy KB private của user 1


@pytest.mark.asyncio
async def test_list_kbs_public_visible_to_others(client, auth_headers, second_user):
    """User 2 thấy public KB của User 1."""
    await client.post("/api/v1/knowledge-bases", json={
        "name": "Public KB", "visibility": "public"
    }, headers=auth_headers)

    _, _, headers2 = second_user
    resp = await client.get("/api/v1/knowledge-bases", headers=headers2)
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


# === Get KB ===

@pytest.mark.asyncio
async def test_get_kb_success(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Test KB"


@pytest.mark.asyncio
async def test_get_kb_not_found(client, auth_headers):
    import uuid
    fake_id = str(uuid.uuid4())
    resp = await client.get(f"/api/v1/knowledge-bases/{fake_id}", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_get_kb_forbidden_for_other_user(client, auth_headers, sample_kb, second_user):
    """User 2 không truy cập được private KB của User 1."""
    _, _, headers2 = second_user
    kb_id = sample_kb["id"]
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=headers2)
    assert resp.status_code == 403


# === Update KB ===

@pytest.mark.asyncio
async def test_update_kb_name(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
        "name": "Updated Name"
    }, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["name"] == "Updated Name"


@pytest.mark.asyncio
async def test_update_kb_visibility(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
        "visibility": "public"
    }, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["visibility"] == "public"


@pytest.mark.asyncio
async def test_update_kb_classification(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
        "classification": "CONFIDENTIAL"
    }, headers=auth_headers)
    assert resp.status_code == 200
    assert resp.json()["classification"] == "CONFIDENTIAL"


@pytest.mark.asyncio
async def test_update_kb_forbidden_for_other_user(client, sample_kb, second_user):
    _, _, headers2 = second_user
    kb_id = sample_kb["id"]
    resp = await client.put(f"/api/v1/knowledge-bases/{kb_id}", json={
        "name": "Hacked"
    }, headers=headers2)
    assert resp.status_code == 403


# === Delete KB ===

@pytest.mark.asyncio
async def test_delete_kb_success(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert resp.status_code == 204

    # Verify deleted — should return 404
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}", headers=auth_headers)
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_delete_kb_forbidden_for_other_user(client, sample_kb, second_user):
    _, _, headers2 = second_user
    kb_id = sample_kb["id"]
    resp = await client.delete(f"/api/v1/knowledge-bases/{kb_id}", headers=headers2)
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_delete_kb_not_found(client, auth_headers):
    import uuid
    resp = await client.delete(f"/api/v1/knowledge-bases/{uuid.uuid4()}", headers=auth_headers)
    assert resp.status_code == 404
