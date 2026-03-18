"""Chunker Service — chia segment thành chunks.

Strategies: recursive_semantic (TEXT), row_group (TABLE).
"""

import logging
import re

from app.services.pipeline.models import Segment, ChunkData

logger = logging.getLogger(__name__)

# Default config
DEFAULT_CHUNK_SIZE = 512  # tokens (ước lượng 1 token ≈ 4 chars)
DEFAULT_OVERLAP = 50
DEFAULT_ROWS_PER_CHUNK = 20
DEFAULT_OVERLAP_ROWS = 2
CHARS_PER_TOKEN = 4  # Ước lượng


def chunk_segments(
    segments: list[Segment],
    config: dict | None = None,
) -> list[ChunkData]:
    """Chia segments thành chunks theo strategy phù hợp."""
    config = config or {}
    chunks = []
    global_idx = 0

    for segment in segments:
        strategy = _get_strategy(segment.content_type)
        segment_chunks = strategy(segment, config)
        for chunk in segment_chunks:
            chunk.chunk_index = global_idx
            global_idx += 1
            chunks.append(chunk)

    logger.info(f"Chunked {len(segments)} segments → {len(chunks)} chunks")
    return chunks


def _get_strategy(content_type: str):
    return {
        "TEXT": _chunk_recursive_semantic,
        "TABLE": _chunk_row_group,
        "CODE": _chunk_ast_semantic,
        "IMAGE_TEXT": _chunk_recursive_semantic,
        "MIXED": _chunk_adaptive,
    }.get(content_type, _chunk_recursive_semantic)


# === Recursive Semantic Chunking (TEXT, IMAGE_TEXT, CODE) ===

def _chunk_recursive_semantic(segment: Segment, config: dict) -> list[ChunkData]:
    text_config = config.get("chunking", {}).get("text", {})
    chunk_size = text_config.get("chunk_size", DEFAULT_CHUNK_SIZE)
    overlap = text_config.get("chunk_overlap", DEFAULT_OVERLAP)
    max_chars = chunk_size * CHARS_PER_TOKEN
    overlap_chars = overlap * CHARS_PER_TOKEN

    text = segment.content
    if not text.strip():
        return []

    separators = ["\n\n", "\n", ". ", " "]
    raw_chunks = _recursive_split(text, separators, max_chars)

    # Thêm overlap giữa các chunks
    chunks = []
    for i, chunk_text in enumerate(raw_chunks):
        if not chunk_text.strip():
            continue

        # Overlap: lấy phần cuối chunk trước
        if i > 0 and overlap_chars > 0:
            prev_tail = raw_chunks[i - 1][-overlap_chars:]
            chunk_text = prev_tail + chunk_text

        token_count = len(chunk_text) // CHARS_PER_TOKEN
        chunks.append(ChunkData(
            content=chunk_text.strip(),
            content_type=segment.content_type,
            chunk_index=0,  # Sẽ được gán lại bởi chunk_segments
            metadata={
                **segment.source_location,
                "chunking_method": "recursive_semantic",
                "context_before": segment.context_before[:200] if segment.context_before else "",
                "context_after": segment.context_after[:200] if segment.context_after else "",
            },
            token_count=token_count,
        ))

    return chunks


def _recursive_split(text: str, separators: list[str], max_chars: int) -> list[str]:
    """Tách đệ quy theo separators, ưu tiên separator lớn trước."""
    if len(text) <= max_chars:
        return [text]

    for sep in separators:
        parts = text.split(sep)
        if len(parts) > 1:
            result = []
            current = ""
            for part in parts:
                candidate = current + sep + part if current else part
                if len(candidate) <= max_chars:
                    current = candidate
                else:
                    if current:
                        result.append(current)
                    # Nếu part đơn lẻ vẫn quá lớn, tách tiếp với separator nhỏ hơn
                    if len(part) > max_chars:
                        remaining_seps = separators[separators.index(sep) + 1:]
                        if remaining_seps:
                            result.extend(_recursive_split(part, remaining_seps, max_chars))
                        else:
                            # Fallback: cắt cứng
                            for j in range(0, len(part), max_chars):
                                result.append(part[j:j + max_chars])
                        current = ""
                    else:
                        current = part
            if current:
                result.append(current)
            return result

    # Không tìm được separator phù hợp → cắt cứng
    return [text[i:i + max_chars] for i in range(0, len(text), max_chars)]


# === Row Group Chunking (TABLE) ===

def _chunk_row_group(segment: Segment, config: dict) -> list[ChunkData]:
    table_config = config.get("chunking", {}).get("table", {})
    rows_per_chunk = table_config.get("rows_per_chunk", DEFAULT_ROWS_PER_CHUNK)
    overlap_rows = table_config.get("overlap_rows", DEFAULT_OVERLAP_ROWS)

    lines = segment.content.strip().split("\n")
    if len(lines) < 2:
        return [ChunkData(
            content=segment.content,
            content_type="TABLE",
            chunk_index=0,
            metadata={**segment.source_location, "chunking_method": "row_group"},
        )]

    # Tách header (2 dòng đầu: header + separator)
    header_lines = []
    data_lines = []
    for i, line in enumerate(lines):
        if i < 2 and ("|---" in line or "| ---" in line or re.match(r'^\|[\s\-|]+\|$', line)):
            header_lines = lines[:i + 1]
            data_lines = lines[i + 1:]
            break
    if not header_lines:
        header_lines = lines[:2]
        data_lines = lines[2:]

    header = "\n".join(header_lines)

    chunks = []
    i = 0
    while i < len(data_lines):
        end = min(i + rows_per_chunk, len(data_lines))
        chunk_rows = data_lines[i:end]
        chunk_content = header + "\n" + "\n".join(chunk_rows)

        token_count = len(chunk_content) // CHARS_PER_TOKEN
        chunks.append(ChunkData(
            content=chunk_content.strip(),
            content_type="TABLE",
            chunk_index=0,
            metadata={
                **segment.source_location,
                "chunking_method": "row_group",
                "rows_in_chunk": len(chunk_rows),
            },
            token_count=token_count,
        ))

        # Tiến lên, trừ overlap
        i = end - overlap_rows if end < len(data_lines) else end

    return chunks


# === AST Semantic Chunking (CODE) ===

# Regex patterns cho function/class boundaries trong các ngôn ngữ phổ biến
_FUNCTION_PATTERNS = [
    re.compile(r'^((?:async\s+)?def\s+\w+)', re.MULTILINE),       # Python
    re.compile(r'^((?:export\s+)?(?:async\s+)?function\s+\w+)', re.MULTILINE),  # JS
    re.compile(r'^(\s*(?:public|private|protected|static)?\s*\w+\s+\w+\s*\()', re.MULTILINE),  # Java/C++
    re.compile(r'^(func\s+\w+)', re.MULTILINE),                    # Go
]

_CLASS_PATTERN = re.compile(r'^(class\s+\w+)', re.MULTILINE)


def _chunk_ast_semantic(segment: Segment, config: dict) -> list[ChunkData]:
    """Chunk code theo function/class boundaries."""
    code_config = config.get("chunking", {}).get("code", {})
    max_chunk_size = code_config.get("max_chunk_size", 1000)
    max_chars = max_chunk_size * CHARS_PER_TOKEN

    text = segment.content
    if not text.strip():
        return []

    # Tìm tất cả function/class boundaries
    boundaries = []
    for pattern in _FUNCTION_PATTERNS + [_CLASS_PATTERN]:
        for match in pattern.finditer(text):
            boundaries.append(match.start())

    if not boundaries:
        # Không tìm thấy boundaries → fallback recursive semantic
        return _chunk_recursive_semantic(segment, config)

    boundaries = sorted(set(boundaries))
    # Thêm cuối file
    boundaries.append(len(text))

    # Trích xuất imports/header (phần trước function đầu tiên)
    header = text[:boundaries[0]].strip()
    header_prefix = (header + "\n\n") if header and len(header) < 500 else ""

    chunks = []
    for i in range(len(boundaries) - 1):
        block = text[boundaries[i]:boundaries[i + 1]].strip()
        if not block:
            continue

        chunk_text = header_prefix + block if header_prefix else block

        # Nếu vẫn quá lớn, tách tiếp
        if len(chunk_text) > max_chars:
            sub_chunks = _recursive_split(chunk_text, ["\n\n", "\n"], max_chars)
            for sc in sub_chunks:
                if sc.strip():
                    chunks.append(ChunkData(
                        content=sc.strip(),
                        content_type="CODE",
                        chunk_index=0,
                        metadata={**segment.source_location, "chunking_method": "ast_semantic"},
                        token_count=len(sc) // CHARS_PER_TOKEN,
                    ))
        else:
            chunks.append(ChunkData(
                content=chunk_text,
                content_type="CODE",
                chunk_index=0,
                metadata={**segment.source_location, "chunking_method": "ast_semantic"},
                token_count=len(chunk_text) // CHARS_PER_TOKEN,
            ))

    return chunks if chunks else _chunk_recursive_semantic(segment, config)


# === Adaptive Chunking (MIXED) ===

def _chunk_adaptive(segment: Segment, config: dict) -> list[ChunkData]:
    """Tự phát hiện ranh giới content types và áp dụng strategy phù hợp."""
    text = segment.content

    # Tách theo double newline trước
    blocks = re.split(r'\n\n+', text)
    sub_segments = []

    for block in blocks:
        block = block.strip()
        if not block:
            continue
        # Detect type cho mỗi block
        ct = _detect_block_type(block)
        sub_segments.append(Segment(
            content=block,
            content_type=ct,
            source_location=segment.source_location,
        ))

    if not sub_segments:
        return []

    # Chunk mỗi sub-segment với strategy phù hợp
    chunks = []
    for sub in sub_segments:
        strategy = {
            "TEXT": _chunk_recursive_semantic,
            "TABLE": _chunk_row_group,
            "CODE": _chunk_ast_semantic,
        }.get(sub.content_type, _chunk_recursive_semantic)
        chunks.extend(strategy(sub, config))

    return chunks


def _detect_block_type(block: str) -> str:
    """Quick detection cho một block nhỏ."""
    lines = block.split("\n")
    table_lines = sum(1 for l in lines if "|" in l and l.strip().startswith("|"))
    if table_lines > len(lines) * 0.5:
        return "TABLE"

    code_indicators = sum(1 for l in lines if re.match(r'^\s*(def |class |import |function |const |let |var |if |for |while |return )', l))
    if code_indicators > len(lines) * 0.3:
        return "CODE"

    return "TEXT"
