"""Pipeline Orchestrator — điều phối xử lý tuần tự.

Document → Parser → Segmenter → Chunker → Embedder → Indexer
"""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.chunk import Chunk
from app.models.document import UploadedDocument
from app.models.knowledge_base import KnowledgeBase
from app.services.minio_client import download_file
from app.services.pipeline.parser import parse_document
from app.services.pipeline.segmenter import segment_content
from app.services.pipeline.chunker import chunk_segments
from app.services.pipeline.embedder import embed_chunks, get_embedder
from app.services.pipeline.indexer import index_chunks

logger = logging.getLogger(__name__)

MAX_RETRIES = 3

# Mapping step name để track chính xác bước bị lỗi
_STEP_NAMES = {1: "parse", 2: "segment", 3: "chunk", 4: "embed", 5: "index"}


async def process_document(
    db: AsyncSession,
    doc_id: str,
    pipeline_config: dict | None = None,
) -> bool:
    """Xử lý 1 document qua toàn bộ pipeline.

    Returns True nếu thành công, False nếu thất bại.
    """
    config = pipeline_config or {}
    current_step = 0

    # 1. Lấy document info
    result = await db.execute(select(UploadedDocument).where(UploadedDocument.id == doc_id))
    doc = result.scalar_one_or_none()
    if doc is None:
        logger.error(f"Document {doc_id} không tồn tại")
        return False

    # Kiểm tra retry limit (chỉ dùng orchestrator retry, không dùng Celery retry)
    if doc.retry_count >= MAX_RETRIES:
        doc.status = "FAILED"
        doc.error_message = f"Đã vượt giới hạn retry ({MAX_RETRIES} lần)"
        await db.commit()
        return False

    # Lấy KB info
    kb_result = await db.execute(select(KnowledgeBase).where(KnowledgeBase.id == doc.kb_id))
    kb = kb_result.scalar_one_or_none()
    if kb is None:
        logger.error(f"KB {doc.kb_id} không tồn tại")
        return False

    # 2. Cleanup chunks cũ trước khi bắt đầu (tránh duplicate khi retry)
    await db.execute(delete(Chunk).where(Chunk.document_id == doc_id))

    # 3. Cập nhật status → PROCESSING
    doc.status = "PROCESSING"
    await db.commit()

    try:
        # 4. Parse: đọc file từ MinIO
        current_step = 1
        logger.info(f"[{doc_id}] Step 1/5: Parsing {doc.filename}")
        file_data = download_file(doc.minio_path)
        blocks = parse_document(file_data, doc.file_type, config.get("parser"))

        if not blocks:
            raise ValueError(f"Parser trả về 0 content blocks cho {doc.filename}")

        # 5. Segment
        current_step = 2
        logger.info(f"[{doc_id}] Step 2/5: Segmenting → {len(blocks)} blocks")
        segments = segment_content(blocks)

        # Cập nhật content_type_detected
        types = set(s.content_type for s in segments)
        doc.content_type_detected = "MIXED" if len(types) > 1 else types.pop()

        # 6. Chunk
        current_step = 3
        logger.info(f"[{doc_id}] Step 3/5: Chunking → {len(segments)} segments")
        chunks = chunk_segments(segments, config)

        if not chunks:
            raise ValueError(f"Chunker trả về 0 chunks cho {doc.filename}")

        # 7. Embed
        current_step = 4
        logger.info(f"[{doc_id}] Step 4/5: Embedding → {len(chunks)} chunks")
        embedder = get_embedder()
        vectors = await embed_chunks(chunks, config, embedder)

        # 8. Index (Milvus + ES)
        current_step = 5
        logger.info(f"[{doc_id}] Step 5/5: Indexing → {len(chunks)} chunks")
        chunk_ids = await index_chunks(
            chunks, vectors, doc_id, str(kb.id), str(kb.user_id)
        )

        # 9. Lưu chunks vào PostgreSQL
        for i, (chunk_data, chunk_id) in enumerate(zip(chunks, chunk_ids)):
            db_chunk = Chunk(
                id=uuid.UUID(chunk_id),
                document_id=doc_id,
                kb_id=kb.id,
                content=chunk_data.content,
                content_type=chunk_data.content_type,
                chunk_index=chunk_data.chunk_index,
                metadata_=chunk_data.metadata,
                token_count=chunk_data.token_count,
                embedding_model=config.get("embedding", {}).get("text", {}).get("model", "jinaai-v3"),
            )
            db.add(db_chunk)

        # 10. Cập nhật document status → COMPLETED
        doc.status = "COMPLETED"
        doc.chunk_count = len(chunks)
        doc.error_message = None
        doc.error_step = None
        await db.commit()

        logger.info(f"[{doc_id}] Ingestion hoàn tất: {len(chunks)} chunks indexed")
        return True

    except Exception as e:
        logger.error(f"[{doc_id}] Ingestion failed at step {_STEP_NAMES.get(current_step, 'unknown')}: {e}")
        doc.retry_count += 1
        doc.error_step = _STEP_NAMES.get(current_step, "unknown")

        if doc.retry_count >= MAX_RETRIES:
            doc.status = "FAILED"
            doc.error_message = str(e)[:1000]
        else:
            doc.status = "PENDING"  # Cho phép retry
            doc.error_message = f"Retry {doc.retry_count}/{MAX_RETRIES}: {str(e)[:500]}"

        await db.commit()
        return False
