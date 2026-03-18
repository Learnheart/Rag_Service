"""Content Segmenter — rule-based detection (Phase 1).

Nhận diện loại nội dung: TEXT, TABLE, CODE, IMAGE_TEXT, MIXED.
"""

import re
import logging

from app.services.pipeline.models import ContentBlock, Segment

logger = logging.getLogger(__name__)

# Patterns phát hiện code
_CODE_PATTERNS = [
    re.compile(r'^\s*(def |class |import |from |if __name__|async def )', re.MULTILINE),  # Python
    re.compile(r'^\s*(function |const |let |var |import |export )', re.MULTILINE),  # JS/TS
    re.compile(r'^\s*(public |private |protected |package |import )', re.MULTILINE),  # Java
    re.compile(r'^\s*(func |type |package |import )', re.MULTILINE),  # Go
    re.compile(r'```[\s\S]*?```'),  # Markdown code blocks
]

# Patterns phát hiện table
_TABLE_PATTERNS = [
    re.compile(r'\|.*\|.*\|'),  # Markdown table
    re.compile(r'<table[\s>]', re.IGNORECASE),  # HTML table
    re.compile(r'^\s*\w+\t\w+\t', re.MULTILINE),  # Tab-separated
]


def segment_content(blocks: list[ContentBlock]) -> list[Segment]:
    """Phân loại content blocks thành segments với content_type label."""
    segments = []
    for i, block in enumerate(blocks):
        content_type = _detect_content_type(block)

        # Context overlap: 1-2 câu trước/sau
        context_before = ""
        context_after = ""
        if i > 0:
            sentences = _extract_last_sentences(blocks[i - 1].content, 2)
            context_before = sentences
        if i < len(blocks) - 1:
            sentences = _extract_first_sentences(blocks[i + 1].content, 2)
            context_after = sentences

        segments.append(Segment(
            content=block.content,
            content_type=content_type,
            source_location={
                "page": block.page,
                "block_type": block.block_type,
                **(block.metadata or {}),
            },
            context_before=context_before,
            context_after=context_after,
        ))

    logger.info(f"Segmented {len(blocks)} blocks → {len(segments)} segments "
                f"({_count_types(segments)})")
    return segments


def _detect_content_type(block: ContentBlock) -> str:
    """Rule-based detection cho content type với confidence scoring."""
    content = block.content

    # Block type từ parser đã xác định (high confidence)
    if block.block_type == "table":
        return "TABLE"
    if block.block_type == "image":
        return "IMAGE_TEXT"

    # Metadata hint từ parser
    if block.metadata.get("is_source_code"):
        return "CODE"

    scores = {"TEXT": 1, "TABLE": 0, "CODE": 0}  # Default bias TEXT

    lines = content.split("\n")
    total_lines = max(len(lines), 1)

    # --- Table detection ---
    table_lines = sum(1 for line in lines if "|" in line)
    tab_lines = sum(1 for line in lines if "\t" in line and line.count("\t") >= 2)
    html_table = bool(re.search(r'<table[\s>]', content, re.IGNORECASE))

    if html_table:
        scores["TABLE"] += 5
    if table_lines / total_lines > 0.5:
        scores["TABLE"] += 4
    elif table_lines / total_lines > 0.3:
        scores["TABLE"] += 2
    if tab_lines / total_lines > 0.5:
        scores["TABLE"] += 3

    # --- Code detection ---
    for pattern in _CODE_PATTERNS:
        if pattern.search(content):
            scores["CODE"] += 2

    # Heuristic: nhiều dấu {} () ; → code
    special_chars = sum(1 for c in content if c in "{}();=")
    if len(content) > 0 and special_chars / len(content) > 0.05:
        scores["CODE"] += 2

    # Indentation patterns (code thường có indent nhất quán)
    indented = sum(1 for line in lines if line.startswith("    ") or line.startswith("\t"))
    if indented / total_lines > 0.4:
        scores["CODE"] += 1

    # Markdown code block
    if "```" in content:
        scores["CODE"] += 3

    # Chọn type có score cao nhất
    best_type = max(scores, key=scores.get)

    # Threshold: nếu best score <= 1 → TEXT (default)
    if scores[best_type] <= 1:
        return "TEXT"

    return best_type


def _extract_last_sentences(text: str, n: int) -> str:
    sentences = re.split(r'[.!?]\s+', text.strip())
    return ". ".join(sentences[-n:]) if sentences else ""


def _extract_first_sentences(text: str, n: int) -> str:
    sentences = re.split(r'[.!?]\s+', text.strip())
    return ". ".join(sentences[:n]) if sentences else ""


def _count_types(segments: list[Segment]) -> str:
    counts = {}
    for s in segments:
        counts[s.content_type] = counts.get(s.content_type, 0) + 1
    return ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
