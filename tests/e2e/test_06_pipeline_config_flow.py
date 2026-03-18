"""E2E Pipeline Config Flow — Get/Update ingestion + retrieval config.

Journeys:
  1. Tạo KB → Get default ingestion config → Update → Verify
  2. Tạo KB → Get default retrieval config → Update → Verify
  3. Authorization: user khác không cấu hình được
"""

import pytest
from httpx import AsyncClient


@pytest.mark.e2e
class TestIngestionConfig:
    """Journey: Ingestion pipeline configuration."""

    async def test_get_default_ingestion_config(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """GET /pipelines/ingestion → 200 + default config."""
        kb_id = kb_of_user_a["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["kb_id"] == kb_id
        assert "chunking" in data
        assert "embedding" in data
        # Verify defaults
        assert data["chunking"]["strategy"] == "recursive_semantic"
        assert data["chunking"]["chunk_size"] == 512

    async def test_update_ingestion_config(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """PUT /pipelines/ingestion → 200 + config updated."""
        kb_id = kb_of_user_a["id"]
        resp = await client.put(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            json={
                "chunking": {
                    "strategy": "recursive_semantic",
                    "chunk_size": 1024,
                    "overlap": 100,
                    "table_rows_per_chunk": 30,
                    "table_overlap_rows": 3,
                },
                "embedding": {
                    "text_model": "jinaai-v3",
                    "table_model": "embed-multilingual-v3.0",
                    "code_model": "voyage_code",
                    "batch_size": 64,
                },
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["chunking"]["chunk_size"] == 1024
        assert data["chunking"]["overlap"] == 100
        assert data["embedding"]["batch_size"] == 64

    async def test_update_then_get_ingestion_config(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """Update → Get → config phản ánh đúng thay đổi."""
        kb_id = kb_of_user_a["id"]

        # Update
        await client.put(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            json={
                "chunking": {"strategy": "recursive_semantic", "chunk_size": 2048, "overlap": 200,
                             "table_rows_per_chunk": 20, "table_overlap_rows": 2},
            },
            headers=auth_headers,
        )

        # Get
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        assert resp.json()["chunking"]["chunk_size"] == 2048


@pytest.mark.e2e
class TestRetrievalConfig:
    """Journey: Retrieval pipeline configuration."""

    async def test_get_default_retrieval_config(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """GET /pipelines/retrieval → 200 + default config."""
        kb_id = kb_of_user_a["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval",
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["kb_id"] == kb_id
        assert "search" in data
        assert "reranking" in data
        assert "llm" in data

    async def test_update_retrieval_config(
        self, client: AsyncClient, auth_headers, kb_of_user_a
    ):
        """PUT /pipelines/retrieval → 200 + config updated."""
        kb_id = kb_of_user_a["id"]
        resp = await client.put(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval",
            json={
                "search": {
                    "vector_weight": 0.7,
                    "text_weight": 0.3,
                    "top_k": 30,
                    "rrf_k": 60,
                    "score_threshold": 0.1,
                },
                "reranking": {
                    "enabled": True,
                    "model": "bge-reranker-v2-m3",
                    "top_k": 5,
                    "score_threshold": 0.5,
                },
                "llm": {
                    "model": "gpt-4",
                    "temperature": 0.3,
                    "max_tokens": 4000,
                },
            },
            headers=auth_headers,
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["search"]["vector_weight"] == 0.7
        assert data["search"]["top_k"] == 30
        assert data["reranking"]["top_k"] == 5
        assert data["llm"]["temperature"] == 0.3


@pytest.mark.e2e
class TestPipelineConfigAuthorization:
    """Authorization: user khác không config được pipeline."""

    async def test_user_b_cannot_get_ingestion_config(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → GET ingestion config của KB A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.get(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/ingestion",
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)

    async def test_user_b_cannot_update_retrieval_config(
        self, client: AsyncClient, kb_of_user_a, user_b
    ):
        """User B → PUT retrieval config của KB A → 403/404."""
        _, _, headers_b = user_b
        kb_id = kb_of_user_a["id"]
        resp = await client.put(
            f"/api/v1/knowledge-bases/{kb_id}/pipelines/retrieval",
            json={
                "search": {
                    "vector_weight": 0.9,
                    "text_weight": 0.1,
                    "top_k": 100,
                    "rrf_k": 60,
                    "score_threshold": 0.0,
                },
            },
            headers=headers_b,
        )
        assert resp.status_code in (403, 404)
