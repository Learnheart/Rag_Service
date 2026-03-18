"""Tests cho Embedder Service."""

import pytest

from app.services.pipeline.models import ChunkData
from app.services.pipeline.embedder import MockEmbedder, embed_chunks, EMBEDDING_DIMENSION


@pytest.mark.asyncio
async def test_mock_embedder_basic():
    embedder = MockEmbedder()
    vectors = await embedder.embed_batch(["hello world"], "mock")
    assert len(vectors) == 1
    assert len(vectors[0]) == EMBEDDING_DIMENSION


@pytest.mark.asyncio
async def test_mock_embedder_batch():
    embedder = MockEmbedder()
    texts = [f"text {i}" for i in range(5)]
    vectors = await embedder.embed_batch(texts, "mock")
    assert len(vectors) == 5
    for v in vectors:
        assert len(v) == EMBEDDING_DIMENSION


@pytest.mark.asyncio
async def test_mock_embedder_deterministic():
    """Cùng text → cùng vector."""
    embedder = MockEmbedder()
    v1 = await embedder.embed_batch(["same text"], "mock")
    v2 = await embedder.embed_batch(["same text"], "mock")
    assert v1[0] == v2[0]


@pytest.mark.asyncio
async def test_mock_embedder_different_texts():
    """Texts khác nhau → vectors khác nhau."""
    embedder = MockEmbedder()
    v1 = await embedder.embed_batch(["text A"], "mock")
    v2 = await embedder.embed_batch(["text B"], "mock")
    assert v1[0] != v2[0]


@pytest.mark.asyncio
async def test_mock_embedder_normalized():
    """Vectors phải được normalize (magnitude ≈ 1)."""
    embedder = MockEmbedder()
    vectors = await embedder.embed_batch(["normalize test"], "mock")
    magnitude = sum(v * v for v in vectors[0]) ** 0.5
    assert abs(magnitude - 1.0) < 0.001


@pytest.mark.asyncio
async def test_embed_chunks():
    chunks = [
        ChunkData(content="Chunk 1", content_type="TEXT", chunk_index=0),
        ChunkData(content="Chunk 2", content_type="TEXT", chunk_index=1),
    ]
    embedder = MockEmbedder()
    vectors = await embed_chunks(chunks, embedder=embedder)
    assert len(vectors) == 2
    assert len(vectors[0]) == EMBEDDING_DIMENSION
