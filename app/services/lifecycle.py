"""Data Lifecycle Management — archive, retention, auto-purge.

Trạng thái: ACTIVE → ARCHIVED → SOFT_DELETED → PURGED
"""

import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Forbidden, NotFound
from app.models.chunk import Chunk
from app.models.document import UploadedDocument
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User
from app.services.audit import log_action

logger = logging.getLogger(__name__)

DEFAULT_RETENTION_DAYS = 30
DEFAULT_ARCHIVE_INACTIVE_DAYS = 90


async def _check_doc_owner(db: AsyncSession, doc: UploadedDocument, user: User) -> None:
    """Kiểm tra user có quyền thao tác trên document (owner KB hoặc admin)."""
    if user.role == "admin":
        return
    kb_result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == doc.kb_id)
    )
    kb = kb_result.scalar_one_or_none()
    if kb is None or kb.user_id != user.id:
        raise Forbidden("Chỉ owner của Knowledge Base mới có quyền thực hiện thao tác này.")


async def archive_document(db: AsyncSession, doc_id: str, user: User) -> UploadedDocument:
    """Chuyển document sang ARCHIVED — không tham gia search nhưng vẫn lưu trữ."""
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.is_active.is_(True),
            UploadedDocument.status.in_(["COMPLETED", "PARTIAL_FAILED"]),
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise NotFound("Document (active, completed)")

    # Kiểm tra quyền
    await _check_doc_owner(db, doc, user)

    doc.status = "ARCHIVED"
    # Vô hiệu chunks trong Milvus/ES (qua is_active flag)
    await db.execute(
        update(Chunk).where(Chunk.document_id == doc_id).values(is_active=False)
    )

    await log_action(db, actor=user, action="ARCHIVE", resource_type="Document", resource_id=doc_id,
                     details={"filename": doc.filename})
    return doc


async def restore_archived_document(db: AsyncSession, doc_id: str, user: User) -> UploadedDocument:
    """Restore document từ ARCHIVED → COMPLETED."""
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.status == "ARCHIVED",
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise NotFound("Document (archived)")

    # Kiểm tra quyền
    await _check_doc_owner(db, doc, user)

    doc.status = "COMPLETED"
    # Kích hoạt lại chunks
    await db.execute(
        update(Chunk).where(Chunk.document_id == doc_id).values(is_active=True)
    )

    await log_action(db, actor=user, action="RESTORE", resource_type="Document", resource_id=doc_id,
                     details={"filename": doc.filename, "from_status": "ARCHIVED"})
    return doc


async def purge_expired_documents(db: AsyncSession, retention_days: int = DEFAULT_RETENTION_DAYS) -> int:
    """Auto-purge documents đã soft-delete quá retention period.

    Xóa vĩnh viễn từ PostgreSQL. MinIO/Milvus/ES cleanup riêng.
    Returns số documents đã purge.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)

    # Tìm documents cần purge
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.is_active.is_(False),
            UploadedDocument.deleted_at.isnot(None),
            UploadedDocument.deleted_at < cutoff,
        )
    )
    docs_to_purge = result.scalars().all()

    if not docs_to_purge:
        return 0

    doc_ids = [doc.id for doc in docs_to_purge]

    # Batch xóa chunks
    await db.execute(delete(Chunk).where(Chunk.document_id.in_(doc_ids)))

    # Xóa files MinIO
    for doc in docs_to_purge:
        try:
            from app.services.minio_client import delete_file
            delete_file(doc.minio_path)
        except Exception as e:
            logger.warning(f"MinIO delete failed cho {doc.minio_path}: {e}")

    # Batch xóa document records
    await db.execute(delete(UploadedDocument).where(UploadedDocument.id.in_(doc_ids)))

    logger.info(f"Purged {len(doc_ids)} expired documents (retention={retention_days} days)")
    return len(doc_ids)


async def get_lifecycle_stats(db: AsyncSession, kb_id=None) -> dict:
    """Thống kê document lifecycle."""
    query = select(
        UploadedDocument.status,
        func.count().label("count"),
    ).group_by(UploadedDocument.status)

    if kb_id:
        query = query.where(UploadedDocument.kb_id == kb_id)

    result = await db.execute(query)
    stats = {row.status: row.count for row in result}
    return stats
