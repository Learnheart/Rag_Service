"""Searcher Service — Hybrid Search (Milvus + ES) + RRF Fusion."""

import hashlib
import logging
from dataclasses import dataclass, field

from app.config import settings
from app.services.retrieval.circuit_breaker import cb_milvus, cb_elasticsearch

logger = logging.getLogger(__name__)

RRF_K = 60
DEFAULT_TOP_K = 20
DEFAULT_VECTOR_WEIGHT = 0.6
DEFAULT_TEXT_WEIGHT = 0.4


@dataclass
class SearchResult:
    chunk_id: str
    content: str
    document_id: str
    kb_id: str
    content_type: str = "TEXT"
    score: float = 0.0
    source: str = ""  # "vector" or "text"
    metadata: dict = field(default_factory=dict)


async def hybrid_search(
    query_text: str,
    query_vectors: dict[str, list[float]],
    kb_id: str,
    config: dict | None = None,
) -> tuple[list[SearchResult], list[str]]:
    """Hybrid search: Vector (Milvus) + Fulltext (ES) + RRF fusion.

    Returns (results, warnings).
    """
    config = config or {}
    search_config = config.get("search", {})
    vector_weight = search_config.get("hybrid", {}).get("weights", {}).get("vector", DEFAULT_VECTOR_WEIGHT)
    text_weight = search_config.get("hybrid", {}).get("weights", {}).get("text", DEFAULT_TEXT_WEIGHT)
    top_k = search_config.get("vector_search", {}).get("top_k_per_collection", DEFAULT_TOP_K)

    vector_results = []
    text_results = []
    warnings = []

    # Vector Search (Milvus)
    if cb_milvus.is_available:
        try:
            vector_results = _search_milvus(query_vectors, kb_id, top_k)
            cb_milvus.record_success()
        except Exception as e:
            cb_milvus.record_failure()
            warnings.append(f"Vector search không khả dụng: {e}")
            logger.warning(f"Milvus search failed: {e}")
    else:
        warnings.append("Vector search tạm thời không khả dụng (circuit breaker open)")

    # Fulltext Search (ES)
    if cb_elasticsearch.is_available:
        try:
            text_results = _search_elasticsearch(query_text, kb_id, top_k)
            cb_elasticsearch.record_success()
        except Exception as e:
            cb_elasticsearch.record_failure()
            warnings.append(f"Fulltext search không khả dụng: {e}")
            logger.warning(f"ES search failed: {e}")
    else:
        warnings.append("Fulltext search tạm thời không khả dụng (circuit breaker open)")

    # Cả 2 đều down
    if not vector_results and not text_results:
        return [], warnings

    # RRF Fusion
    fused = _rrf_fusion(vector_results, text_results, vector_weight, text_weight)

    # Deduplication
    fused = _deduplicate(fused)

    return fused, warnings


def _search_milvus(query_vectors: dict[str, list[float]], kb_id: str, top_k: int) -> list[SearchResult]:
    """Search trên tất cả Milvus collections."""
    from pymilvus import Collection, connections, utility

    try:
        connections.connect(alias="default", host=settings.MILVUS_HOST, port=settings.MILVUS_PORT)
    except Exception:
        pass  # Already connected

    results = []
    collections_map = {
        "text": "kb_text",
        "table": "kb_table",
        "code": "kb_code",
    }

    for content_type, col_name in collections_map.items():
        if not utility.has_collection(col_name):
            continue
        vector = query_vectors.get(content_type)
        if vector is None:
            continue

        col = Collection(col_name)
        col.load()
        hits = col.search(
            data=[vector],
            anns_field="embedding",
            param={"metric_type": "COSINE", "params": {"nprobe": 10}},
            limit=top_k,
            expr=f'kb_id == "{kb_id}" && is_active == true',
            output_fields=["chunk_id", "document_id", "kb_id"],
        )

        for hit_list in hits:
            for rank, hit in enumerate(hit_list):
                results.append(SearchResult(
                    chunk_id=hit.entity.get("chunk_id"),
                    content="",  # Sẽ lấy từ PostgreSQL sau
                    document_id=hit.entity.get("document_id"),
                    kb_id=hit.entity.get("kb_id"),
                    content_type=content_type.upper(),
                    score=hit.score,
                    source="vector",
                    metadata={"rank": rank, "collection": col_name},
                ))

    return results


def _search_elasticsearch(query_text: str, kb_id: str, top_k: int) -> list[SearchResult]:
    """Search trên tất cả ES indices."""
    from elasticsearch import Elasticsearch

    es = Elasticsearch(settings.ELASTICSEARCH_URL)
    results = []
    indices = ["kb_text_keyword", "kb_table_keyword", "kb_code_keyword"]

    for index in indices:
        if not es.indices.exists(index=index):
            continue
        try:
            resp = es.search(
                index=index,
                query={
                    "bool": {
                        "must": {"multi_match": {
                            "query": query_text,
                            "fields": ["content", "metadata.title^1.5"],
                        }},
                        "filter": [
                            {"term": {"kb_id": kb_id}},
                            {"term": {"is_active": True}},
                        ],
                    }
                },
                size=top_k,
                _source=["chunk_id", "content", "document_id", "kb_id", "metadata"],
            )
            for rank, hit in enumerate(resp["hits"]["hits"]):
                src = hit["_source"]
                results.append(SearchResult(
                    chunk_id=src.get("chunk_id", hit["_id"]),
                    content=src.get("content", ""),
                    document_id=src.get("document_id", ""),
                    kb_id=src.get("kb_id", ""),
                    score=hit["_score"],
                    source="text",
                    metadata={"rank": rank, "index": index, **(src.get("metadata") or {})},
                ))
        except Exception as e:
            logger.warning(f"ES search failed on {index}: {e}")

    return results


def _rrf_fusion(
    vector_results: list[SearchResult],
    text_results: list[SearchResult],
    vector_weight: float,
    text_weight: float,
) -> list[SearchResult]:
    """Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    result_map: dict[str, SearchResult] = {}

    for rank, r in enumerate(vector_results):
        rrf = (1 / (RRF_K + rank)) * vector_weight
        scores[r.chunk_id] = scores.get(r.chunk_id, 0) + rrf
        if r.chunk_id not in result_map:
            result_map[r.chunk_id] = r

    for rank, r in enumerate(text_results):
        rrf = (1 / (RRF_K + rank)) * text_weight
        scores[r.chunk_id] = scores.get(r.chunk_id, 0) + rrf
        if r.chunk_id not in result_map:
            result_map[r.chunk_id] = r
        elif not result_map[r.chunk_id].content and r.content:
            result_map[r.chunk_id].content = r.content

    # Sort by RRF score
    sorted_ids = sorted(scores.keys(), key=lambda cid: scores[cid], reverse=True)
    results = []
    for cid in sorted_ids[:100]:  # Max 100
        r = result_map[cid]
        r.score = scores[cid]
        r.source = "hybrid"
        results.append(r)

    return results


def _deduplicate(results: list[SearchResult], threshold: float = 0.95) -> list[SearchResult]:
    """Deduplicate bằng content hash."""
    seen_hashes: dict[str, int] = {}
    deduped = []

    for r in results:
        if r.content:
            h = hashlib.md5(r.content.encode()).hexdigest()
            if h in seen_hashes:
                continue
            seen_hashes[h] = len(deduped)
        deduped.append(r)

    return deduped
