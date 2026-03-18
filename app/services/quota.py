from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.core.exceptions import QuotaExceeded
from app.models.document import UploadedDocument
from app.models.knowledge_base import KnowledgeBase


async def check_kb_quota(db: AsyncSession, user_id) -> None:
    result = await db.execute(
        select(func.count()).select_from(KnowledgeBase).where(
            KnowledgeBase.user_id == user_id,
            KnowledgeBase.is_active.is_(True),
        )
    )
    count = result.scalar()
    if count >= settings.MAX_KB_PER_USER:
        raise QuotaExceeded("Knowledge Base", settings.MAX_KB_PER_USER)


async def check_doc_quota(db: AsyncSession, kb_id) -> None:
    result = await db.execute(
        select(func.count()).select_from(UploadedDocument).where(
            UploadedDocument.kb_id == kb_id,
            UploadedDocument.is_active.is_(True),
        )
    )
    count = result.scalar()
    if count >= settings.MAX_DOCS_PER_KB:
        raise QuotaExceeded("documents trong Knowledge Base", settings.MAX_DOCS_PER_KB)


async def check_storage_quota(db: AsyncSession, user_id, additional_bytes: int = 0) -> None:
    result = await db.execute(
        select(func.coalesce(func.sum(UploadedDocument.file_size), 0)).where(
            UploadedDocument.kb_id.in_(
                select(KnowledgeBase.id).where(
                    KnowledgeBase.user_id == user_id,
                    KnowledgeBase.is_active.is_(True),
                )
            ),
            UploadedDocument.is_active.is_(True),
        )
    )
    current_bytes = result.scalar()
    limit_bytes = settings.MAX_STORAGE_GB * 1024 * 1024 * 1024
    if (current_bytes + additional_bytes) > limit_bytes:
        raise QuotaExceeded("storage", settings.MAX_STORAGE_GB)


def check_file_size(file_size: int) -> None:
    max_bytes = settings.MAX_DOC_SIZE_MB * 1024 * 1024
    if file_size > max_bytes:
        from app.core.exceptions import FileTooLarge
        raise FileTooLarge(settings.MAX_DOC_SIZE_MB, round(file_size / 1024 / 1024, 1))
