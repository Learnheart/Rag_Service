"""Embedder Service — tạo vector embeddings qua AIEP.

Phase 2: Single model (jinaai-v3) cho tất cả content types.
Phase 3: Multi-model routing theo content_type.
"""

import logging
from typing import Protocol

import httpx

from app.config import settings
from app.services.pipeline.models import ChunkData

logger = logging.getLogger(__name__)

EMBEDDING_DIMENSION = 3072
DEFAULT_BATCH_SIZE = 32
MAX_RETRIES = 3


class EmbedderClient(Protocol):
    """Interface cho embedding client."""
    async def embed_batch(self, texts: list[str], model: str) -> list[list[float]]: ...


class AIEPEmbedder:
    """Gọi AIEP API để tạo embeddings."""

    def __init__(self, base_url: str = "", api_key: str = ""):
        self.base_url = base_url or settings.AIEP_BASE_URL
        self.api_key = api_key or settings.AIEP_API_KEY

    async def embed_batch(self, texts: list[str], model: str = "jinaai-v3") -> list[list[float]]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        payload = {
            "model": model,
            "input": texts,
        }

        for attempt in range(MAX_RETRIES):
            try:
                async with httpx.AsyncClient(timeout=60) as client:
                    resp = await client.post(
                        f"{self.base_url}/v1/embeddings",
                        json=payload,
                        headers=headers,
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return [item["embedding"] for item in data["data"]]
            except Exception as e:
                wait = 2 ** (attempt + 1)
                logger.warning(f"AIEP embed attempt {attempt + 1} failed: {e}, retry in {wait}s")
                if attempt == MAX_RETRIES - 1:
                    raise
                import asyncio
                await asyncio.sleep(wait)
        return []  # Unreachable


class MockEmbedder:
    """Mock embedder cho local dev / testing — trả về random vectors."""

    async def embed_batch(self, texts: list[str], model: str = "mock") -> list[list[float]]:
        import hashlib
        import struct

        vectors = []
        for text in texts:
            # Deterministic pseudo-random vector từ text hash
            h = hashlib.sha256(text.encode()).digest()
            seed = struct.unpack("<I", h[:4])[0]
            import random
            rng = random.Random(seed)
            vec = [rng.gauss(0, 1) for _ in range(EMBEDDING_DIMENSION)]
            # Normalize
            norm = sum(v * v for v in vec) ** 0.5
            vec = [v / norm for v in vec]
            vectors.append(vec)
        return vectors


def get_embedder() -> EmbedderClient:
    """Factory: trả về AIEP embedder nếu configured, mock nếu không."""
    if settings.AIEP_BASE_URL and settings.AIEP_API_KEY:
        return AIEPEmbedder()
    logger.warning("AIEP chưa cấu hình — sử dụng MockEmbedder")
    return MockEmbedder()


# Multi-model routing: content_type → model
_MODEL_ROUTING = {
    "TEXT": "jinaai-v3",
    "IMAGE_TEXT": "jinaai-v3",
    "TABLE": "embed-multilingual-v3.0",
    "CODE": "voyage_code",
    "MIXED": "jinaai-v3",
}

# Prefix cho TABLE embedding
_MODEL_PREFIXES = {
    "embed-multilingual-v3.0": "Represent this table for retrieval: ",
}


def _get_model_for_content_type(content_type: str, config: dict) -> str:
    """Lấy model phù hợp theo content_type, có thể override bằng config."""
    embedding_config = config.get("embedding", {})
    # Cho phép override per content_type trong config
    ct_lower = content_type.lower()
    if ct_lower in embedding_config and "model" in embedding_config[ct_lower]:
        return embedding_config[ct_lower]["model"]
    return _MODEL_ROUTING.get(content_type, "jinaai-v3")


async def embed_chunks(
    chunks: list[ChunkData],
    config: dict | None = None,
    embedder: EmbedderClient | None = None,
) -> list[list[float]]:
    """Embed danh sách chunks với multi-model routing theo content_type."""
    config = config or {}
    embedder = embedder or get_embedder()

    embedding_config = config.get("embedding", {}).get("text", {})
    batch_size = embedding_config.get("batch_size", DEFAULT_BATCH_SIZE)

    # Nhóm chunks theo model
    model_groups: dict[str, list[int]] = {}
    for i, chunk in enumerate(chunks):
        model = _get_model_for_content_type(chunk.content_type, config)
        model_groups.setdefault(model, []).append(i)

    # Embed từng nhóm
    all_vectors: list[list[float] | None] = [None] * len(chunks)

    for model, indices in model_groups.items():
        prefix = _MODEL_PREFIXES.get(model, "")
        texts = [prefix + chunks[i].content for i in indices]

        for batch_start in range(0, len(texts), batch_size):
            batch = texts[batch_start:batch_start + batch_size]
            batch_indices = indices[batch_start:batch_start + batch_size]
            vectors = await embedder.embed_batch(batch, model)
            for idx, vec in zip(batch_indices, vectors):
                all_vectors[idx] = vec

        logger.info(f"Embedded {len(indices)} chunks with model={model}")

    return all_vectors
