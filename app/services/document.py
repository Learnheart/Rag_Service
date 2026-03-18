import hashlib
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ALLOWED_FILE_TYPES, settings
from app.core.exceptions import ConflictError, FileTypeNotAllowed, Forbidden, NotFound
from app.models.chunk import Chunk
from app.models.document import UploadedDocument
from app.models.knowledge_base import KnowledgeBase
from app.models.user import User
from app.services.audit import log_action
from app.services.minio_client import async_upload_file, upload_file
from app.services.quota import check_doc_quota, check_file_size, check_storage_quota

logger = logging.getLogger(__name__)


def _make_doc_id(kb_id: uuid.UUID, filename: str) -> str:
    return hashlib.sha256(f"{kb_id}:{filename}".encode()).hexdigest()


def _sanitize_filename(filename: str) -> str:
    """Loại bỏ ký tự nguy hiểm khỏi tên file."""
    # Loại bỏ path separators và null bytes
    for ch in ("/", "\\", "\x00", ".."):
        filename = filename.replace(ch, "_")
    # Giới hạn độ dài
    if len(filename) > 255:
        filename = filename[:255]
    return filename.strip()


def _validate_file_type(filename: str) -> str:
    """Validate và trả về file extension. Raise nếu không hợp lệ."""
    if "." not in filename:
        raise FileTypeNotAllowed("unknown", sorted(ALLOWED_FILE_TYPES))
    file_type = filename.rsplit(".", 1)[-1].lower()
    if file_type not in ALLOWED_FILE_TYPES:
        raise FileTypeNotAllowed(file_type, sorted(ALLOWED_FILE_TYPES))
    return file_type


async def _check_doc_kb_access(db: AsyncSession, doc: UploadedDocument, user: User) -> None:
    """Kiểm tra user có quyền truy cập KB chứa document này không."""
    kb_result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == doc.kb_id)
    )
    kb = kb_result.scalar_one_or_none()
    if kb is None:
        raise NotFound("Knowledge Base")
    if user.role == "admin":
        return
    if kb.user_id == user.id:
        return
    if kb.visibility == "public":
        return
    # Kiểm tra shared access
    from app.models.knowledge_base import KBPermission
    perm_result = await db.execute(
        select(KBPermission).where(
            KBPermission.kb_id == doc.kb_id,
            KBPermission.target_type == "user",
            KBPermission.target_id == user.id,
        )
    )
    if perm_result.scalar_one_or_none() is not None:
        return
    raise Forbidden("Bạn không có quyền truy cập document này.")


async def upload_document(
    db: AsyncSession,
    kb: KnowledgeBase,
    user: User,
    filename: str,
    file_data: bytes,
    content_type: str,
    conflict_strategy: str = "skip",
) -> UploadedDocument | dict | None:
    file_size = len(file_data)
    check_file_size(file_size)

    # Sanitize filename và validate file type
    filename = _sanitize_filename(filename)
    file_type = _validate_file_type(filename)

    await check_doc_quota(db, kb.id)
    await check_storage_quota(db, user.id, file_size)

    doc_id = _make_doc_id(kb.id, filename)

    # Kiểm tra conflict
    result = await db.execute(
        select(UploadedDocument).where(UploadedDocument.id == doc_id)
    )
    existing = result.scalar_one_or_none()

    if existing and existing.is_active:
        if conflict_strategy == "skip":
            return None  # Bỏ qua
        elif conflict_strategy == "rename":
            # Thêm suffix vào filename
            base, ext = filename.rsplit(".", 1) if "." in filename else (filename, "")
            suffix = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
            filename = f"{base}_{suffix}.{ext}" if ext else f"{base}_{suffix}"
            doc_id = _make_doc_id(kb.id, filename)
        elif conflict_strategy == "replace":
            # Replace: cập nhật document cũ với file mới
            minio_path = f"{kb.id}/documents/{doc_id}.{file_type}"
            await async_upload_file(minio_path, file_data, content_type)
            existing.file_size = file_size
            existing.file_type = file_type
            existing.minio_path = minio_path
            existing.status = "PENDING"
            existing.error_message = None
            existing.error_step = None
            existing.retry_count = 0
            existing.chunk_count = 0
            existing.content_type_detected = None
            await db.flush()
            await log_action(db, actor=user, action="UPLOAD", resource_type="Document", resource_id=doc_id,
                             details={"filename": filename, "action": "replace"})
            return existing

    # Upload lên MinIO (async để không block event loop)
    minio_path = f"{kb.id}/documents/{doc_id}.{file_type}"
    await async_upload_file(minio_path, file_data, content_type)

    doc = UploadedDocument(
        id=doc_id,
        kb_id=kb.id,
        filename=filename,
        file_type=file_type,
        file_size=file_size,
        minio_path=minio_path,
        status="PENDING",
        classification_level=kb.classification_level,  # Kế thừa từ KB
    )
    db.add(doc)
    await db.flush()

    await log_action(db, actor=user, action="UPLOAD", resource_type="Document", resource_id=doc_id,
                     details={"filename": filename, "file_type": file_type, "file_size": file_size,
                              "classification": kb.classification_level})
    return doc


async def list_documents(db: AsyncSession, kb_id: uuid.UUID, page: int = 1, page_size: int = 20):
    base_query = select(UploadedDocument).where(
        UploadedDocument.kb_id == kb_id,
        UploadedDocument.is_active.is_(True),
    )

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total = count_result.scalar()

    result = await db.execute(
        base_query.order_by(UploadedDocument.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    docs = result.scalars().all()
    return docs, total


async def get_document(db: AsyncSession, doc_id: str, user: User | None = None) -> UploadedDocument:
    result = await db.execute(
        select(UploadedDocument).where(UploadedDocument.id == doc_id, UploadedDocument.is_active.is_(True))
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise NotFound("Document")

    # Kiểm tra quyền truy cập KB
    if user is not None:
        await _check_doc_kb_access(db, doc, user)

    # Audit log khi truy cập CONFIDENTIAL document
    if user and doc.classification_level == "CONFIDENTIAL":
        await log_action(db, actor=user, action="ACCESS_CONFIDENTIAL",
                         resource_type="Document", resource_id=doc_id,
                         details={"filename": doc.filename})
    return doc


async def delete_document(db: AsyncSession, doc_id: str, user: User) -> None:
    doc = await get_document(db, doc_id, user)

    doc.is_active = False
    doc.deleted_at = datetime.now(timezone.utc)

    # Cascade: disable chunks trong PostgreSQL
    await db.execute(
        update(Chunk).where(Chunk.document_id == doc_id).values(is_active=False)
    )

    await log_action(db, actor=user, action="DELETE", resource_type="Document", resource_id=doc_id,
                     details={"filename": doc.filename})


async def list_trash(db: AsyncSession, kb_id: uuid.UUID, page: int = 1, page_size: int = 20):
    base_query = select(UploadedDocument).where(
        UploadedDocument.kb_id == kb_id,
        UploadedDocument.is_active.is_(False),
        UploadedDocument.deleted_at.isnot(None),
    )

    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total = count_result.scalar()

    result = await db.execute(
        base_query.order_by(UploadedDocument.deleted_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    docs = result.scalars().all()
    return docs, total


async def restore_document(db: AsyncSession, doc_id: str, user: User) -> UploadedDocument:
    result = await db.execute(
        select(UploadedDocument).where(
            UploadedDocument.id == doc_id,
            UploadedDocument.is_active.is_(False),
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise NotFound("Document trong Trash")

    # Kiểm tra quyền: chỉ owner hoặc admin mới được restore
    await _check_doc_kb_access(db, doc, user)

    doc.is_active = True
    doc.deleted_at = None

    # Re-enable chunks
    await db.execute(
        update(Chunk).where(Chunk.document_id == doc_id).values(is_active=True)
    )

    await log_action(db, actor=user, action="RESTORE", resource_type="Document", resource_id=doc_id,
                     details={"filename": doc.filename})
    return doc
