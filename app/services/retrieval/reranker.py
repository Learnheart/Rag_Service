"""Reranker Service — cross-encoder reranking qua AIEP."""

import logging

import httpx

from app.config import settings
from app.services.retrieval.circuit_breaker import cb_reranker
from app.services.retrieval.searcher import SearchResult

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 10
SCORE_THRESHOLD = 0.3


async def rerank(
    query: str,
    results: list[SearchResult],
    config: dict | None = None,
) -> tuple[list[SearchResult], str | None]:
    """Rerank results bằng cross-encoder. Returns (reranked_results, warning)."""
    config = config or {}
    rerank_config = config.get("reranking", {})

    if not rerank_config.get("enabled", True):
        return results, None

    if not results:
        return results, None

    if not cb_reranker.is_available:
        return results, "Reranker tạm thời không khả dụng (circuit breaker open)"

    top_k = rerank_config.get("top_k", DEFAULT_TOP_K)
    threshold = rerank_config.get("score_threshold", SCORE_THRESHOLD)

    try:
        scores = await _call_reranker(query, [r.content or r.chunk_id for r in results])
        cb_reranker.record_success()

        # Gắn score và sort
        scored = list(zip(results, scores))
        scored.sort(key=lambda x: x[1], reverse=True)

        # Filter by threshold + top_k
        reranked = []
        for r, score in scored[:top_k]:
            if score >= threshold:
                r.score = score
                r.metadata["reranker_score"] = score
                reranked.append(r)

        return reranked, None

    except Exception as e:
        cb_reranker.record_failure()
        warning = f"Reranker lỗi, skip reranking: {e}"
        logger.warning(warning)
        return results[:top_k], warning


async def _call_reranker(query: str, documents: list[str]) -> list[float]:
    """Gọi AIEP reranker API."""
    if not settings.AIEP_BASE_URL or not settings.AIEP_API_KEY:
        # Mock reranker: trả về score giảm dần
        return [1.0 - i * 0.05 for i in range(len(documents))]

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {settings.AIEP_API_KEY}"}
    payload = {"model": "bge-reranker-v2-m3", "query": query, "documents": documents}

    async with httpx.AsyncClient(timeout=5) as client:
        resp = await client.post(f"{settings.AIEP_BASE_URL}/v1/rerank", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return [item["relevance_score"] for item in data["results"]]
