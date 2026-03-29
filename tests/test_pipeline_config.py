"""Tests cho Pipeline Configuration APIs."""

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


async def _setup(client):
    """Helper: register user + create KB, trả (headers, kb_id)."""
    data = {"email": f"u_{uuid.uuid4().hex[:8]}@test.com", "password": "Test@12345", "display_name": "T"}
    resp = await client.post("/api/v1/auth/register", json=data)
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}
    resp = await client.post(
        "/api/v1/knowledge-bases",
        json={"name": "Config KB", "visibility": "private"},
        headers=headers,
    )
    return headers, resp.json()["id"]


# --- Ingestion Config Tests ---

@pytest.mark.asyncio
async def test_get_ingestion_config_defaults(client: AsyncClient):
    """GET trả smart defaults khi chưa có config."""
    headers, kb_id = await _setup(client)
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["kb_id"] == kb_id
    assert data["chunking"]["strategy"] == "recursive_semantic"
    assert data["chunking"]["chunk_size"] == 512
    assert data["embedding"]["text_model"] == "jinaai-v3"
    assert data["pipeline_id"] is None


@pytest.mark.asyncio
async def test_update_ingestion_config(client: AsyncClient):
    """PUT cập nhật config thành công."""
    headers, kb_id = await _setup(client)
    resp = await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
        json={"chunking": {"strategy": "adaptive", "chunk_size": 1024, "overlap": 100,
                           "table_rows_per_chunk": 20, "table_overlap_rows": 2}},
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["chunking"]["strategy"] == "adaptive"
    assert data["chunking"]["chunk_size"] == 1024
    assert data["pipeline_id"] is not None


@pytest.mark.asyncio
async def test_update_ingestion_partial_merge(client: AsyncClient):
    """PUT chỉ gửi chunking, embedding giữ nguyên defaults."""
    headers, kb_id = await _setup(client)
    # Update chunking
    await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
        json={"chunking": {"strategy": "row_group", "chunk_size": 256, "overlap": 20,
                           "table_rows_per_chunk": 10, "table_overlap_rows": 1}},
        headers=headers,
    )
    # GET: embedding vẫn là defaults
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion", headers=headers)
    data = resp.json()
    assert data["chunking"]["strategy"] == "row_group"
    assert data["embedding"]["text_model"] == "jinaai-v3"


@pytest.mark.asyncio
async def test_update_ingestion_second_update_overwrites(client: AsyncClient):
    """PUT lần 2 ghi đè config cũ."""
    headers, kb_id = await _setup(client)
    await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
        json={"embedding": {"text_model": "custom-model", "table_model": "x", "code_model": "y", "batch_size": 64}},
        headers=headers,
    )
    await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
        json={"embedding": {"text_model": "new-model", "table_model": "x", "code_model": "y", "batch_size": 128}},
        headers=headers,
    )
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion", headers=headers)
    assert resp.json()["embedding"]["text_model"] == "new-model"
    assert resp.json()["embedding"]["batch_size"] == 128


# --- Retrieval Config Tests ---

@pytest.mark.asyncio
async def test_get_retrieval_config_defaults(client: AsyncClient):
    """GET trả smart defaults khi chưa có config."""
    headers, kb_id = await _setup(client)
    resp = await client.get(f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["search"]["vector_weight"] == 0.6
    assert data["reranking"]["enabled"] is True
    assert data["llm"]["model"] == "gpt-4"


@pytest.mark.asyncio
async def test_update_retrieval_config(client: AsyncClient):
    """PUT cập nhật retrieval config thành công."""
    headers, kb_id = await _setup(client)
    resp = await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval",
        json={
            "search": {"vector_weight": 0.8, "text_weight": 0.2, "top_k": 50, "rrf_k": 60, "score_threshold": 0.1},
            "reranking": {"enabled": False, "model": "bge-reranker-v2-m3", "top_k": 10, "score_threshold": 0.3},
        },
        headers=headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["search"]["vector_weight"] == 0.8
    assert data["reranking"]["enabled"] is False
    # LLM giữ defaults
    assert data["llm"]["model"] == "gpt-4"


@pytest.mark.asyncio
async def test_pipeline_config_non_owner_forbidden(client: AsyncClient):
    """User khác owner không được update config."""
    headers1, kb_id = await _setup(client)
    # Register user 2
    data2 = {"email": f"u2_{uuid.uuid4().hex[:8]}@test.com", "password": "Test@12345", "display_name": "T2"}
    resp = await client.post("/api/v1/auth/register", json=data2)
    headers2 = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    resp = await client.put(
        f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
        json={"chunking": {"strategy": "adaptive", "chunk_size": 1024, "overlap": 100,
                           "table_rows_per_chunk": 20, "table_overlap_rows": 2}},
        headers=headers2,
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_pipeline_config_not_found_kb(client: AsyncClient):
    """Config cho KB không tồn tại trả 404."""
    data = {"email": f"u_{uuid.uuid4().hex[:8]}@test.com", "password": "Test@12345", "display_name": "T"}
    resp = await client.post("/api/v1/auth/register", json=data)
    headers = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    resp = await client.get(f"/api/v1/knowledge-bases/{uuid.uuid4()}/pipelines/ingestion", headers=headers)
    assert resp.status_code == 404
