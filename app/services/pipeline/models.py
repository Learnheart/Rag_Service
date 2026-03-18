"""Data classes dùng chung cho pipeline services."""

from dataclasses import dataclass, field


@dataclass
class ContentBlock:
    """Đầu ra của Parser — một khối nội dung từ tài liệu."""
    content: str
    page: int | None = None
    block_type: str = "text"  # text, table, image
    metadata: dict = field(default_factory=dict)


@dataclass
class Segment:
    """Đầu ra của Content Segmenter — segment với content_type label."""
    content: str
    content_type: str  # TEXT, TABLE, CODE, IMAGE_TEXT, MIXED
    source_location: dict = field(default_factory=dict)
    context_before: str = ""
    context_after: str = ""


@dataclass
class ChunkData:
    """Đầu ra của Chunker — chunk sẵn sàng cho embedding."""
    content: str
    content_type: str
    chunk_index: int
    metadata: dict = field(default_factory=dict)
    token_count: int | None = None
