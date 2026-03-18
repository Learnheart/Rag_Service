"""LLM Generation Service — sinh câu trả lời từ context qua AIEP."""

import logging

import httpx

from app.config import settings
from app.services.retrieval.circuit_breaker import cb_llm
from app.services.retrieval.searcher import SearchResult

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """Bạn là trợ lý AI thông minh. Dựa trên các đoạn tài liệu được cung cấp, hãy trả lời câu hỏi của người dùng một cách chính xác và đầy đủ.

Quy tắc:
- Chỉ trả lời dựa trên thông tin trong tài liệu được cung cấp
- Nếu không tìm thấy thông tin liên quan, hãy nói rõ
- Trích dẫn nguồn tài liệu khi có thể
- Trả lời bằng tiếng Việt (trừ khi người dùng hỏi bằng ngôn ngữ khác)"""


async def generate_answer(
    query: str,
    chunks: list[SearchResult],
    config: dict | None = None,
) -> tuple[str, str | None]:
    """Sinh câu trả lời từ context. Returns (answer, warning)."""
    config = config or {}
    llm_config = config.get("llm", {})

    if not chunks:
        return "Không tìm thấy tài liệu liên quan để trả lời câu hỏi.", None

    if not cb_llm.is_available:
        snippets = _format_snippets(chunks)
        return snippets, "LLM tạm thời không khả dụng. Hiển thị kết quả tìm kiếm trực tiếp."

    temperature = llm_config.get("temperature", 0.7)
    model = llm_config.get("model", "gpt-4")

    # Build context
    context = _build_context(chunks)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": f"Tài liệu tham khảo:\n\n{context}\n\nCâu hỏi: {query}"},
    ]

    try:
        answer = await _call_llm(messages, model, temperature)
        cb_llm.record_success()
        return answer, None
    except Exception as e:
        cb_llm.record_failure()
        warning = f"LLM lỗi: {e}. Hiển thị kết quả tìm kiếm trực tiếp."
        logger.warning(warning)
        return _format_snippets(chunks), warning


async def _call_llm(messages: list[dict], model: str, temperature: float) -> str:
    """Gọi AIEP LLM API."""
    if not settings.AIEP_BASE_URL or not settings.AIEP_API_KEY:
        # Mock LLM: tạo answer từ context
        return _mock_answer(messages)

    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {settings.AIEP_API_KEY}"}
    payload = {"model": model, "messages": messages, "temperature": temperature, "max_tokens": 2000}

    async with httpx.AsyncClient(timeout=30) as client:
        resp = await client.post(f"{settings.AIEP_BASE_URL}/v1/chat/completions", json=payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


def _build_context(chunks: list[SearchResult], max_chunks: int = 10) -> str:
    parts = []
    for i, chunk in enumerate(chunks[:max_chunks]):
        parts.append(f"[Nguồn {i + 1}] (document: {chunk.document_id}, score: {chunk.score:.3f})\n{chunk.content}")
    return "\n\n---\n\n".join(parts)


def _format_snippets(chunks: list[SearchResult]) -> str:
    parts = []
    for i, chunk in enumerate(chunks[:5]):
        snippet = chunk.content[:300] + "..." if len(chunk.content) > 300 else chunk.content
        parts.append(f"**Kết quả {i + 1}** (score: {chunk.score:.3f}):\n{snippet}")
    return "\n\n".join(parts)


def _mock_answer(messages: list[dict]) -> str:
    """Mock answer cho local dev."""
    user_msg = messages[-1]["content"] if messages else ""
    # Trích xuất nội dung từ context
    if "Tài liệu tham khảo:" in user_msg:
        context_part = user_msg.split("Câu hỏi:")[0].replace("Tài liệu tham khảo:", "").strip()
        first_source = context_part.split("---")[0].strip()[:500]
        query_part = user_msg.split("Câu hỏi:")[-1].strip() if "Câu hỏi:" in user_msg else ""
        return f"Dựa trên tài liệu được cung cấp, {first_source[:200]}..."
    return "Không có đủ thông tin để trả lời câu hỏi này."
