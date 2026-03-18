"""Tests cho Chunker Service."""

from app.services.pipeline.models import Segment
from app.services.pipeline.chunker import chunk_segments


def test_chunk_short_text():
    """Text ngắn → 1 chunk."""
    segments = [Segment(content="Đoạn văn ngắn.", content_type="TEXT")]
    chunks = chunk_segments(segments)
    assert len(chunks) == 1
    assert chunks[0].content_type == "TEXT"
    assert chunks[0].chunk_index == 0


def test_chunk_long_text():
    """Text dài → nhiều chunks."""
    # Tạo text ~3000 chars (≈750 tokens) → nên tách thành 2+ chunks (default 512 tokens)
    long_text = "Đây là một câu rất dài. " * 200
    segments = [Segment(content=long_text, content_type="TEXT")]
    chunks = chunk_segments(segments)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.content_type == "TEXT"
        assert chunk.content.strip() != ""


def test_chunk_preserves_order():
    """Chunk indices phải tăng dần."""
    text = "Đoạn 1.\n\nĐoạn 2.\n\nĐoạn 3."
    segments = [Segment(content=text, content_type="TEXT")]
    chunks = chunk_segments(segments)
    for i, chunk in enumerate(chunks):
        assert chunk.chunk_index == i


def test_chunk_table_row_group():
    """Table → row group chunking."""
    header = "| Tên | Tuổi | Thành phố |\n| --- | --- | --- |"
    rows = "\n".join(f"| User{i} | {20+i} | City{i} |" for i in range(30))
    table = f"{header}\n{rows}"

    segments = [Segment(content=table, content_type="TABLE")]
    config = {"chunking": {"table": {"rows_per_chunk": 10, "overlap_rows": 2}}}
    chunks = chunk_segments(segments, config)

    assert len(chunks) >= 3  # 30 rows / 10 per chunk ≈ 3-4 chunks
    for chunk in chunks:
        assert chunk.content_type == "TABLE"
        assert "Tên" in chunk.content  # Header preserved


def test_chunk_table_small():
    """Table nhỏ → 1 chunk."""
    table = "| A | B |\n| --- | --- |\n| 1 | 2 |\n| 3 | 4 |"
    segments = [Segment(content=table, content_type="TABLE")]
    chunks = chunk_segments(segments)
    assert len(chunks) == 1


def test_chunk_multiple_segments():
    """Nhiều segments → chunks liên tục."""
    segments = [
        Segment(content="Văn bản đầu.", content_type="TEXT"),
        Segment(content="| A | B |\n| --- | --- |\n| 1 | 2 |", content_type="TABLE"),
        Segment(content="Văn bản cuối.", content_type="TEXT"),
    ]
    chunks = chunk_segments(segments)
    assert len(chunks) == 3
    assert chunks[0].content_type == "TEXT"
    assert chunks[1].content_type == "TABLE"
    assert chunks[2].content_type == "TEXT"
    # Indices liên tục
    assert [c.chunk_index for c in chunks] == [0, 1, 2]


def test_chunk_with_custom_config():
    """Custom chunk size."""
    text = "Word " * 500  # ~500 words ≈ 500 tokens
    segments = [Segment(content=text, content_type="TEXT")]
    config = {"chunking": {"text": {"chunk_size": 100, "chunk_overlap": 10}}}
    chunks = chunk_segments(segments, config)
    assert len(chunks) >= 4  # 500 tokens / 100 per chunk ≈ 5


def test_chunk_empty_segment():
    """Segment rỗng → 0 chunks."""
    segments = [Segment(content="", content_type="TEXT")]
    chunks = chunk_segments(segments)
    assert len(chunks) == 0


def test_chunk_metadata():
    """Chunks phải có metadata."""
    segments = [Segment(
        content="Nội dung test.",
        content_type="TEXT",
        source_location={"page": 5},
        context_before="Context trước",
    )]
    chunks = chunk_segments(segments)
    assert chunks[0].metadata.get("page") == 5
    assert chunks[0].metadata.get("chunking_method") == "recursive_semantic"
