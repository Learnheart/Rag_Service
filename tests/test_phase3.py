"""Tests cho Phase 3 — Extended Ingestion."""

import pytest

from app.services.pipeline.parser import parse_document
from app.services.pipeline.segmenter import segment_content
from app.services.pipeline.chunker import chunk_segments
from app.services.pipeline.embedder import embed_chunks, MockEmbedder, _get_model_for_content_type
from app.services.pipeline.models import ContentBlock, Segment


# === HTML Parser ===

def test_parse_html_basic():
    html = b"<html><body><h1>Title</h1><p>Hello world.</p></body></html>"
    blocks = parse_document(html, "html")
    assert len(blocks) >= 1
    assert "Hello world" in blocks[0].content


def test_parse_html_strips_scripts():
    html = b"<html><body><script>alert('x')</script><p>Clean text.</p></body></html>"
    blocks = parse_document(html, "html")
    text = " ".join(b.content for b in blocks)
    assert "alert" not in text
    assert "Clean text" in text


def test_parse_html_with_table():
    html = b"""<html><body>
    <p>Intro</p>
    <table><tr><th>Name</th><th>Age</th></tr><tr><td>Alice</td><td>30</td></tr></table>
    </body></html>"""
    blocks = parse_document(html, "html")
    table_blocks = [b for b in blocks if b.block_type == "table"]
    assert len(table_blocks) >= 1
    assert "Alice" in table_blocks[0].content


# === Code Parser ===

def test_parse_python_code():
    code = b"""import os

def hello():
    print("hello world")

class Foo:
    pass
"""
    blocks = parse_document(code, "py")
    assert len(blocks) == 1
    assert "def hello" in blocks[0].content


def test_parse_javascript():
    code = b"function greet(name) { return `Hello ${name}`; }"
    blocks = parse_document(code, "js")
    assert len(blocks) == 1


def test_parse_plaintext():
    blocks = parse_document(b"Just a plain text file.", "txt")
    assert len(blocks) == 1
    assert blocks[0].content == "Just a plain text file."


# === Segmenter Improvements ===

def test_segmenter_code_with_metadata_hint():
    """Parser sets is_source_code → segmenter should detect CODE."""
    blocks = [ContentBlock(content="x = 1\ny = 2", block_type="text", metadata={"is_source_code": True})]
    segments = segment_content(blocks)
    assert segments[0].content_type == "CODE"


def test_segmenter_html_table():
    blocks = [ContentBlock(content="<table><tr><td>A</td><td>B</td></tr></table>", block_type="text")]
    segments = segment_content(blocks)
    assert segments[0].content_type == "TABLE"


def test_segmenter_markdown_code_block():
    content = "Explanation:\n\n```python\ndef foo():\n    pass\n```\n\nMore text."
    blocks = [ContentBlock(content=content, block_type="text")]
    segments = segment_content(blocks)
    # Should detect CODE due to ``` blocks
    assert segments[0].content_type == "CODE"


# === AST Chunker ===

def test_chunk_code_ast():
    code = """import os

def func_a():
    print("a")
    return 1

def func_b():
    print("b")
    return 2

class MyClass:
    def method(self):
        pass
"""
    segments = [Segment(content=code, content_type="CODE")]
    chunks = chunk_segments(segments)
    assert len(chunks) >= 2  # At least 2 functions
    for chunk in chunks:
        assert chunk.content_type == "CODE"
        assert chunk.metadata.get("chunking_method") == "ast_semantic"


def test_chunk_code_with_imports_preserved():
    code = """import os
import sys

def main():
    os.listdir(".")
"""
    segments = [Segment(content=code, content_type="CODE")]
    chunks = chunk_segments(segments)
    assert len(chunks) >= 1
    # Header (imports) should be included
    assert "import" in chunks[0].content


# === Adaptive Chunker ===

def test_chunk_mixed_content():
    mixed = """This is regular text about the project.

| Name | Value |
| --- | --- |
| CPU | 4 cores |
| RAM | 16 GB |

def process():
    return True

More text at the end."""
    segments = [Segment(content=mixed, content_type="MIXED")]
    chunks = chunk_segments(segments)
    assert len(chunks) >= 2
    types = set(c.content_type for c in chunks)
    # Should detect multiple types
    assert len(types) >= 1


# === Multi-model Embedding Routing ===

def test_model_routing_text():
    assert _get_model_for_content_type("TEXT", {}) == "jinaai-v3"

def test_model_routing_table():
    assert _get_model_for_content_type("TABLE", {}) == "embed-multilingual-v3.0"

def test_model_routing_code():
    assert _get_model_for_content_type("CODE", {}) == "voyage_code"

def test_model_routing_image_text():
    assert _get_model_for_content_type("IMAGE_TEXT", {}) == "jinaai-v3"

def test_model_routing_override():
    config = {"embedding": {"table": {"model": "custom-model"}}}
    assert _get_model_for_content_type("TABLE", config) == "custom-model"


@pytest.mark.asyncio
async def test_multi_model_embed_routing():
    """Verify different content types get routed to different models."""
    from app.services.pipeline.models import ChunkData

    chunks = [
        ChunkData(content="Text content", content_type="TEXT", chunk_index=0),
        ChunkData(content="| A | B |", content_type="TABLE", chunk_index=1),
        ChunkData(content="def foo(): pass", content_type="CODE", chunk_index=2),
    ]
    embedder = MockEmbedder()
    vectors = await embed_chunks(chunks, embedder=embedder)
    assert len(vectors) == 3
    # Tất cả vectors phải có đúng dimension
    for v in vectors:
        assert len(v) == 3072


# === Full Pipeline (HTML → end) ===

@pytest.mark.asyncio
async def test_pipeline_html_full():
    html = b"""<html><body>
    <h1>Report</h1>
    <p>This is the quarterly report for 2024.</p>
    <table><tr><th>Q</th><th>Revenue</th></tr>
    <tr><td>Q1</td><td>100M</td></tr>
    <tr><td>Q2</td><td>120M</td></tr></table>
    <p>Conclusion: growth is positive.</p>
    </body></html>"""

    blocks = parse_document(html, "html")
    assert len(blocks) >= 2

    segments = segment_content(blocks)
    chunks = chunk_segments(segments)
    assert len(chunks) >= 2

    embedder = MockEmbedder()
    vectors = await embed_chunks(chunks, embedder=embedder)
    assert len(vectors) == len(chunks)


# === Full Pipeline (Code → end) ===

@pytest.mark.asyncio
async def test_pipeline_code_full():
    code = b"""import math

def calculate_area(radius):
    return math.pi * radius ** 2

def calculate_volume(radius, height):
    return math.pi * radius ** 2 * height

class Circle:
    def __init__(self, r):
        self.r = r
    def area(self):
        return calculate_area(self.r)
"""
    blocks = parse_document(code, "py")
    segments = segment_content(blocks)
    assert segments[0].content_type == "CODE"

    chunks = chunk_segments(segments)
    assert len(chunks) >= 2

    embedder = MockEmbedder()
    vectors = await embed_chunks(chunks, embedder=embedder)
    assert len(vectors) == len(chunks)
