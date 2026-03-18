import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Forbidden, NotFound
from app.models.chunk import Chunk
from app.models.document import UploadedDocument
from app.models.knowledge_base import KBPermission, KnowledgeBase
from app.models.user import User
from app.schemas.knowledge_base import KBCreateRequest, KBUpdateRequest
from app.services.audit import log_action
from app.services.quota import check_kb_quota


async def create_kb(db: AsyncSession, req: KBCreateRequest, user: User) -> KnowledgeBase:
    await check_kb_quota(db, user.id)
    kb = KnowledgeBase(
        user_id=user.id,
        name=req.name,
        description=req.description,
        visibility=req.visibility,
        classification_level=req.classification,
    )
    db.add(kb)
    await db.flush()

    await log_action(db, actor=user, action="CREATE", resource_type="KB", resource_id=str(kb.id),
                     details={"name": req.name, "visibility": req.visibility})
    return kb


async def list_kbs(db: AsyncSession, user: User, page: int = 1, page_size: int = 20):
    # User thấy: KBs mình sở hữu + KBs public + KBs được share
    base_query = select(KnowledgeBase).where(KnowledgeBase.is_active.is_(True))

    if user.role != "admin":
        shared_kb_ids = select(KBPermission.kb_id).where(
            KBPermission.target_type == "user",
            KBPermission.target_id == user.id,
        )
        base_query = base_query.where(
            (KnowledgeBase.user_id == user.id)
            | (KnowledgeBase.visibility == "public")
            | (KnowledgeBase.id.in_(shared_kb_ids))
        )

    # Count
    count_result = await db.execute(select(func.count()).select_from(base_query.subquery()))
    total = count_result.scalar()

    # Paginate
    result = await db.execute(
        base_query.order_by(KnowledgeBase.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    kbs = result.scalars().all()
    return kbs, total


async def get_kb(db: AsyncSession, kb_id: uuid.UUID, user: User) -> KnowledgeBase:
    kb = await _get_kb_or_404(db, kb_id)
    await _check_kb_access(db, kb, user)
    return kb


async def update_kb(db: AsyncSession, kb_id: uuid.UUID, req: KBUpdateRequest, user: User) -> KnowledgeBase:
    kb = await _get_kb_or_404(db, kb_id)
    _check_kb_owner(kb, user)

    changes = {}
    if req.name is not None:
        changes["name"] = {"before": kb.name, "after": req.name}
        kb.name = req.name
    if req.description is not None:
        kb.description = req.description
    if req.visibility is not None:
        changes["visibility"] = {"before": kb.visibility, "after": req.visibility}
        kb.visibility = req.visibility
    if req.classification is not None:
        changes["classification"] = {"before": kb.classification_level, "after": req.classification}
        kb.classification_level = req.classification

    await log_action(db, actor=user, action="UPDATE", resource_type="KB", resource_id=str(kb.id), details=changes)
    return kb


async def delete_kb(db: AsyncSession, kb_id: uuid.UUID, user: User) -> None:
    kb = await _get_kb_or_404(db, kb_id)
    _check_kb_owner(kb, user)

    kb.is_active = False

    # Cascade soft delete documents
    await db.execute(
        update(UploadedDocument)
        .where(UploadedDocument.kb_id == kb_id, UploadedDocument.is_active.is_(True))
        .values(is_active=False)
    )

    # Cascade disable chunks
    await db.execute(
        update(Chunk)
        .where(Chunk.kb_id == kb_id, Chunk.is_active.is_(True))
        .values(is_active=False)
    )

    await log_action(db, actor=user, action="DELETE", resource_type="KB", resource_id=str(kb.id),
                     details={"name": kb.name})


async def get_doc_count(db: AsyncSession, kb_id: uuid.UUID) -> int:
    result = await db.execute(
        select(func.count()).select_from(UploadedDocument).where(
            UploadedDocument.kb_id == kb_id,
            UploadedDocument.is_active.is_(True),
        )
    )
    return result.scalar()


# --- Helpers ---

async def _get_kb_or_404(db: AsyncSession, kb_id: uuid.UUID) -> KnowledgeBase:
    result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.is_active.is_(True))
    )
    kb = result.scalar_one_or_none()
    if kb is None:
        raise NotFound("Knowledge Base")
    return kb


def _check_kb_owner(kb: KnowledgeBase, user: User):
    if user.role == "admin":
        return
    if kb.user_id != user.id:
        raise Forbidden("Chỉ owner của Knowledge Base mới có quyền thực hiện thao tác này.")


async def _check_kb_access(db: AsyncSession, kb: KnowledgeBase, user: User):
    """Kiểm tra quyền truy cập KB — owner, admin, public, hoặc shared."""
    if user.role == "admin":
        return
    if kb.user_id == user.id:
        return
    if kb.visibility == "public":
        return
    # Kiểm tra shared access qua bảng kb_permissions
    result = await db.execute(
        select(KBPermission.id).where(
            KBPermission.kb_id == kb.id,
            KBPermission.target_type == "user",
            KBPermission.target_id == user.id,
        )
    )
    if result.scalar_one_or_none() is not None:
        return
    raise Forbidden("Bạn không có quyền truy cập Knowledge Base này.")
