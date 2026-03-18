"""Tests cho Phase 4 — Retrieval Pipeline."""

import pytest
import time

from app.services.retrieval.circuit_breaker import CircuitBreaker, CBState
from app.services.retrieval.searcher import SearchResult, _rrf_fusion, _deduplicate
from app.services.retrieval.reranker import rerank
from app.services.retrieval.llm import generate_answer, _build_context, _mock_answer


# === Circuit Breaker ===

def test_cb_starts_closed():
    cb = CircuitBreaker("test")
    assert cb.state == CBState.CLOSED
    assert cb.is_available is True


def test_cb_opens_after_threshold():
    cb = CircuitBreaker("test", failure_threshold=3, window_seconds=10)
    for _ in range(3):
        cb.record_failure()
    assert cb.state == CBState.OPEN
    assert cb.is_available is False


def test_cb_does_not_open_below_threshold():
    cb = CircuitBreaker("test", failure_threshold=5)
    for _ in range(4):
        cb.record_failure()
    assert cb.state == CBState.CLOSED


def test_cb_recovers_after_timeout():
    cb = CircuitBreaker("test", failure_threshold=2, recovery_seconds=0.1)
    cb.record_failure()
    cb.record_failure()
    assert cb.state == CBState.OPEN
    time.sleep(0.15)
    assert cb.is_available is True  # HALF_OPEN
    assert cb.state == CBState.HALF_OPEN


def test_cb_closes_on_success_after_half_open():
    cb = CircuitBreaker("test", failure_threshold=2, recovery_seconds=0.1)
    cb.record_failure()
    cb.record_failure()
    time.sleep(0.15)
    _ = cb.is_available  # Trigger HALF_OPEN
    cb.record_success()
    assert cb.state == CBState.CLOSED


def test_cb_reopens_on_failure_in_half_open():
    cb = CircuitBreaker("test", failure_threshold=2, recovery_seconds=0.1)
    cb.record_failure()
    cb.record_failure()
    time.sleep(0.15)
    _ = cb.is_available
    cb.record_failure()
    assert cb.state == CBState.OPEN


# === RRF Fusion ===

def test_rrf_fusion_basic():
    vector = [
        SearchResult(chunk_id="a", content="A", document_id="d1", kb_id="k1", score=0.9, source="vector"),
        SearchResult(chunk_id="b", content="B", document_id="d1", kb_id="k1", score=0.8, source="vector"),
    ]
    text = [
        SearchResult(chunk_id="b", content="B", document_id="d1", kb_id="k1", score=5.0, source="text"),
        SearchResult(chunk_id="c", content="C", document_id="d1", kb_id="k1", score=4.0, source="text"),
    ]
    fused = _rrf_fusion(vector, text, 0.6, 0.4)
    assert len(fused) == 3  # a, b, c

    # "b" xuất hiện ở cả 2 → score cao nhất
    ids = [r.chunk_id for r in fused]
    assert ids[0] == "b"


def test_rrf_fusion_vector_only():
    vector = [SearchResult(chunk_id="x", content="X", document_id="d1", kb_id="k1", score=0.9, source="vector")]
    fused = _rrf_fusion(vector, [], 0.6, 0.4)
    assert len(fused) == 1
    assert fused[0].chunk_id == "x"


def test_rrf_fusion_text_only():
    text = [SearchResult(chunk_id="y", content="Y", document_id="d1", kb_id="k1", score=3.0, source="text")]
    fused = _rrf_fusion([], text, 0.6, 0.4)
    assert len(fused) == 1


def test_rrf_fusion_empty():
    fused = _rrf_fusion([], [], 0.6, 0.4)
    assert fused == []


def test_rrf_fusion_ordering():
    """Kết quả phải sorted by RRF score giảm dần."""
    vector = [
        SearchResult(chunk_id=f"v{i}", content=f"V{i}", document_id="d1", kb_id="k1", score=1 - i * 0.1, source="vector")
        for i in range(5)
    ]
    text = [
        SearchResult(chunk_id=f"t{i}", content=f"T{i}", document_id="d1", kb_id="k1", score=5 - i, source="text")
        for i in range(5)
    ]
    fused = _rrf_fusion(vector, text, 0.6, 0.4)
    scores = [r.score for r in fused]
    assert scores == sorted(scores, reverse=True)


# === Deduplication ===

def test_dedup_removes_duplicates():
    results = [
        SearchResult(chunk_id="a", content="Same content", document_id="d1", kb_id="k1", score=0.9),
        SearchResult(chunk_id="b", content="Same content", document_id="d1", kb_id="k1", score=0.8),
    ]
    deduped = _deduplicate(results)
    assert len(deduped) == 1
    assert deduped[0].chunk_id == "a"  # Giữ score cao hơn (xuất hiện trước)


def test_dedup_keeps_different():
    results = [
        SearchResult(chunk_id="a", content="Content A", document_id="d1", kb_id="k1", score=0.9),
        SearchResult(chunk_id="b", content="Content B", document_id="d1", kb_id="k1", score=0.8),
    ]
    deduped = _deduplicate(results)
    assert len(deduped) == 2


def test_dedup_empty():
    assert _deduplicate([]) == []


# === Reranker ===

@pytest.mark.asyncio
async def test_rerank_mock():
    results = [
        SearchResult(chunk_id="a", content="Relevant content about query", document_id="d1", kb_id="k1", score=0.5),
        SearchResult(chunk_id="b", content="Less relevant", document_id="d1", kb_id="k1", score=0.4),
        SearchResult(chunk_id="c", content="Irrelevant", document_id="d1", kb_id="k1", score=0.3),
    ]
    reranked, warning = await rerank("test query", results)
    assert warning is None
    assert len(reranked) <= 10
    assert len(reranked) >= 1


@pytest.mark.asyncio
async def test_rerank_empty():
    reranked, warning = await rerank("test", [])
    assert reranked == []
    assert warning is None


@pytest.mark.asyncio
async def test_rerank_disabled():
    results = [SearchResult(chunk_id="a", content="X", document_id="d1", kb_id="k1", score=0.5)]
    reranked, warning = await rerank("test", results, config={"reranking": {"enabled": False}})
    assert len(reranked) == 1
    assert warning is None


# === LLM Generation ===

@pytest.mark.asyncio
async def test_llm_generate_mock():
    chunks = [
        SearchResult(chunk_id="a", content="Doanh thu Q3 2025 đạt 150 tỷ đồng", document_id="d1", kb_id="k1", score=0.9),
    ]
    answer, warning = await generate_answer("Doanh thu Q3?", chunks)
    assert len(answer) > 0
    assert warning is None


@pytest.mark.asyncio
async def test_llm_generate_empty_chunks():
    answer, warning = await generate_answer("test?", [])
    assert "Không tìm thấy" in answer


def test_build_context():
    chunks = [
        SearchResult(chunk_id="a", content="Content A", document_id="d1", kb_id="k1", score=0.9),
        SearchResult(chunk_id="b", content="Content B", document_id="d2", kb_id="k1", score=0.8),
    ]
    ctx = _build_context(chunks)
    assert "Content A" in ctx
    assert "Content B" in ctx
    assert "Nguồn 1" in ctx


def test_mock_answer():
    messages = [
        {"role": "system", "content": "System prompt"},
        {"role": "user", "content": "Tài liệu tham khảo:\n\nNội dung test\n\nCâu hỏi: Test?"},
    ]
    answer = _mock_answer(messages)
    assert len(answer) > 0
    assert "Dựa trên tài liệu" in answer


# === Query API (via HTTP) ===

@pytest.mark.asyncio
async def test_query_api_no_results(client, auth_headers, sample_kb):
    """Query KB trống → không có kết quả."""
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/query",
        json={"query": "test query"},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "answer" in data
    assert "sources" in data
    assert "metadata" in data
    assert "latency_ms" in data["metadata"]


@pytest.mark.asyncio
async def test_query_api_without_auth(client, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/query",
        json={"query": "test"},
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_query_api_with_config(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/query",
        json={
            "query": "test query",
            "pipeline_config": {
                "search": {"mode": "hybrid"},
                "reranking": {"enabled": False},
            },
        },
        headers=auth_headers,
    )
    assert resp.status_code == 200


@pytest.mark.asyncio
async def test_query_api_empty_query(client, auth_headers, sample_kb):
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/query",
        json={"query": ""},
        headers=auth_headers,
    )
    assert resp.status_code == 422  # Validation error


@pytest.mark.asyncio
async def test_query_api_forbidden_kb(client, sample_kb, second_user):
    """User 2 không được query private KB của User 1."""
    _, _, headers2 = second_user
    kb_id = sample_kb["id"]
    resp = await client.post(
        f"/api/v1/knowledge-bases/{kb_id}/query",
        json={"query": "test"},
        headers=headers2,
    )
    assert resp.status_code == 403
