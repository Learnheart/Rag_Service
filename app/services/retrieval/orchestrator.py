"""Retrieval Pipeline Orchestrator — điều phối toàn bộ luồng query.

Query → Embed → Search → Rerank → LLM → Response
"""

import logging
import time
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.knowledge_base import KnowledgeBase
from app.models.audit import AuditLog
from app.services.pipeline.embedder import get_embedder, _MODEL_ROUTING
from app.services.retrieval.searcher import hybrid_search, SearchResult
from app.services.retrieval.reranker import rerank
from app.services.retrieval.llm import generate_answer

logger = logging.getLogger(__name__)


async def process_query(
    db: AsyncSession,
    query: str,
    kb_id: str,
    user_id: str,
    user_role: str,
    config: dict | None = None,
) -> dict:
    """Xử lý query qua retrieval pipeline. Returns response dict."""
    config = config or {}
    latency = {}
    warnings = []
    t_start = time.time()

    logger.info(
        f"[query] Received query on kb={kb_id}",
        extra={"kb_id": kb_id, "user_id": user_id, "query": query[:200]},
    )

    # 1. Embed query (multi-model)
    t = time.time()
    query_vectors = await _embed_query(query)
    latency["embedding_ms"] = int((time.time() - t) * 1000)

    # 2. Hybrid Search
    t = time.time()
    search_results, search_warnings = await hybrid_search(query, query_vectors, kb_id, config)
    warnings.extend(search_warnings)
    latency["search_ms"] = int((time.time() - t) * 1000)

    if not search_results:
        logger.info(
            f"[query] No results for kb={kb_id}",
            extra={"kb_id": kb_id, "embedding_ms": latency["embedding_ms"],
                    "search_ms": latency["search_ms"], "result_count": 0},
        )
        return _build_response("", "Không tìm thấy tài liệu liên quan.", [], latency, warnings, t_start)

    # Enrich content từ PostgreSQL nếu thiếu (vector search chỉ trả ID)
    search_results = await _enrich_content(db, search_results)

    # 3. Rerank
    t = time.time()
    reranked, rerank_warning = await rerank(query, search_results, config)
    if rerank_warning:
        warnings.append(rerank_warning)
    latency["reranking_ms"] = int((time.time() - t) * 1000)

    # 4. LLM Generation
    t = time.time()
    answer, llm_warning = await generate_answer(query, reranked, config)
    if llm_warning:
        warnings.append(llm_warning)
    latency["llm_generation_ms"] = int((time.time() - t) * 1000)

    # 5. Audit logging cho CONFIDENTIAL KB
    await _audit_confidential_query(db, kb_id, query, reranked, user_id, user_role)

    total_ms = int((time.time() - t_start) * 1000)
    logger.info(
        f"[query] Completed kb={kb_id} → {len(reranked)} sources in {total_ms}ms",
        extra={
            "kb_id": kb_id, "user_id": user_id,
            "result_count": len(reranked), "source_count": min(len(reranked), 10),
            "embedding_ms": latency["embedding_ms"],
            "search_ms": latency["search_ms"],
            "reranking_ms": latency["reranking_ms"],
            "llm_generation_ms": latency["llm_generation_ms"],
            "total_ms": total_ms,
            "search_mode": "hybrid",
        },
    )

    return _build_response(query, answer, reranked, latency, warnings, t_start)


async def _embed_query(query: str) -> dict[str, list[float]]:
    """Embed query qua tất cả models — song song bằng asyncio.gather."""
    import asyncio
    embedder = get_embedder()

    async def _embed_one(key: str, model: str, text: str) -> tuple[str, list[float]]:
        vecs = await embedder.embed_batch([text], model)
        return key, vecs[0]

    tasks = []
    for content_type, model in _MODEL_ROUTING.items():
        if content_type in ("TEXT", "TABLE", "CODE"):
            key = content_type.lower()
            prefix = "Represent this query for table retrieval: " if content_type == "TABLE" else ""
            tasks.append(_embed_one(key, model, prefix + query))

    results = await asyncio.gather(*tasks)
    return {key: vec for key, vec in results}


async def _enrich_content(db: AsyncSession, results: list[SearchResult]) -> list[SearchResult]:
    """Lấy content từ PostgreSQL cho results thiếu content (từ Milvus)."""
    from app.models.chunk import Chunk

    missing = [r for r in results if not r.content]
    if not missing:
        return results

    chunk_ids = [r.chunk_id for r in missing]
    # Batch query
    from sqlalchemy.dialects.postgresql import UUID
    result = await db.execute(
        select(Chunk).where(Chunk.id.in_([uuid.UUID(cid) for cid in chunk_ids]))
    )
    chunks_map = {str(c.id): c for c in result.scalars().all()}

    for r in missing:
        if r.chunk_id in chunks_map:
            r.content = chunks_map[r.chunk_id].content

    return results


async def _audit_confidential_query(
    db: AsyncSession, kb_id: str, query: str, results: list[SearchResult],
    user_id: str, user_role: str,
):
    """Ghi audit log nếu query truy cập CONFIDENTIAL KB."""
    kb_result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == uuid.UUID(kb_id))
    )
    kb = kb_result.scalar_one_or_none()
    if kb and kb.classification_level == "CONFIDENTIAL":
        audit = AuditLog(
            actor_id=uuid.UUID(user_id),
            actor_role=user_role,
            action="QUERY_CONFIDENTIAL",
            resource_type="KB",
            resource_id=kb_id,
            details={
                "query": query,
                "retrieved_chunk_ids": [r.chunk_id for r in results[:10]],
                "result_count": len(results),
            },
        )
        db.add(audit)
        await db.flush()


def _build_response(
    query: str, answer: str, results: list[SearchResult],
    latency: dict, warnings: list, t_start: float,
) -> dict:
    latency["total_ms"] = int((time.time() - t_start) * 1000)

    sources = []
    for r in results[:10]:
        sources.append({
            "chunk_id": r.chunk_id,
            "document_id": r.document_id,
            "content": r.content[:500] if r.content else "",
            "relevance_score": round(r.score, 4),
            "reranker_score": r.metadata.get("reranker_score"),
            "content_type": r.content_type,
        })

    response = {
        "answer": answer,
        "sources": sources,
        "metadata": {
            "total_chunks_retrieved": len(results),
            "latency_ms": latency,
            "search_mode": "hybrid",
            "correlation_id": str(uuid.uuid4()),
        },
    }

    if warnings:
        response["warnings"] = [{"type": "SEARCH_DEGRADED", "message": w} for w in warnings]

    return response
