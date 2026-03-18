"""Tests cho Content Segmenter."""

from app.services.pipeline.models import ContentBlock
from app.services.pipeline.segmenter import segment_content


def test_segment_text_block():
    blocks = [ContentBlock(content="Đây là văn bản thuần. Không có code hay bảng.", block_type="text")]
    segments = segment_content(blocks)
    assert len(segments) == 1
    assert segments[0].content_type == "TEXT"


def test_segment_table_block():
    blocks = [ContentBlock(
        content="| Tên | Tuổi |\n| --- | --- |\n| Alice | 30 |\n| Bob | 25 |",
        block_type="table"
    )]
    segments = segment_content(blocks)
    assert len(segments) == 1
    assert segments[0].content_type == "TABLE"


def test_segment_code_detection():
    code = """import os
import sys

def main():
    print("hello")

if __name__ == "__main__":
    main()
"""
    blocks = [ContentBlock(content=code, block_type="text")]
    segments = segment_content(blocks)
    assert len(segments) == 1
    assert segments[0].content_type == "CODE"


def test_segment_markdown_table_in_text():
    content = """| Product | Price |
| --- | --- |
| Apple | 1.5 |
| Banana | 0.5 |
| Cherry | 3.0 |"""
    blocks = [ContentBlock(content=content, block_type="text")]
    segments = segment_content(blocks)
    assert segments[0].content_type == "TABLE"


def test_segment_context_overlap():
    blocks = [
        ContentBlock(content="Câu đầu tiên. Câu thứ hai.", block_type="text"),
        ContentBlock(content="Nội dung chính ở đây.", block_type="text"),
        ContentBlock(content="Câu cuối cùng. Kết thúc.", block_type="text"),
    ]
    segments = segment_content(blocks)
    assert len(segments) == 3
    # Segment giữa phải có context
    assert segments[1].context_before != ""
    assert segments[1].context_after != ""


def test_segment_empty_blocks():
    segments = segment_content([])
    assert segments == []


def test_segment_multiple_types():
    blocks = [
        ContentBlock(content="Đoạn văn bản giới thiệu.", block_type="text"),
        ContentBlock(content="| A | B |\n| --- | --- |\n| 1 | 2 |", block_type="table"),
    ]
    segments = segment_content(blocks)
    assert segments[0].content_type == "TEXT"
    assert segments[1].content_type == "TABLE"
