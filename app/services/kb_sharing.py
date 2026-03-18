"""Service cho KB Sharing & Permission management."""

import uuid
import logging

from sqlalchemy import select, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, Forbidden, NotFound
from app.models.knowledge_base import KBPermission, KnowledgeBase
from app.models.user import User
from app.schemas.knowledge_base import KBShareRequest
from app.services.audit import log_action

logger = logging.getLogger(__name__)


async def share_kb(
    db: AsyncSession,
    kb_id: uuid.UUID,
    req: KBShareRequest,
    user: User,
) -> KBPermission:
    """Chia sẻ KB cho user/group khác."""
    kb = await _get_kb_or_404(db, kb_id)
    _check_owner(kb, user)

    target_uuid = uuid.UUID(req.target_id)

    # Không cho share cho chính mình
    if req.target_type == "user" and target_uuid == user.id:
        raise ConflictError("Không thể chia sẻ Knowledge Base cho chính mình.")

    # Kiểm tra target user tồn tại
    if req.target_type == "user":
        result = await db.execute(select(User.id).where(User.id == target_uuid))
        if result.scalar_one_or_none() is None:
            raise NotFound("User đích")

    # Kiểm tra duplicate
    result = await db.execute(
        select(KBPermission.id).where(
            KBPermission.kb_id == kb_id,
            KBPermission.target_type == req.target_type,
            KBPermission.target_id == target_uuid,
        )
    )
    if result.scalar_one_or_none() is not None:
        raise ConflictError("User/Group này đã được chia sẻ quyền truy cập.")

    perm = KBPermission(
        kb_id=kb_id,
        target_type=req.target_type,
        target_id=target_uuid,
        permission_level=req.permission_level,
        granted_by=user.id,
    )
    db.add(perm)
    await db.flush()

    await log_action(
        db, actor=user, action="PERM_SHARE_KB", resource_type="KB",
        resource_id=str(kb_id),
        details={
            "target_type": req.target_type,
            "target_id": req.target_id,
            "permission_level": req.permission_level,
        },
    )

    return perm


async def revoke_share(
    db: AsyncSession,
    kb_id: uuid.UUID,
    share_id: uuid.UUID,
    user: User,
) -> None:
    """Thu hồi quyền chia sẻ KB."""
    kb = await _get_kb_or_404(db, kb_id)
    _check_owner(kb, user)

    result = await db.execute(
        select(KBPermission).where(
            KBPermission.id == share_id,
            KBPermission.kb_id == kb_id,
        )
    )
    perm = result.scalar_one_or_none()
    if perm is None:
        raise NotFound("Permission")

    await db.execute(delete(KBPermission).where(KBPermission.id == share_id))

    await log_action(
        db, actor=user, action="PERM_REVOKE_KB", resource_type="KB",
        resource_id=str(kb_id),
        details={
            "target_type": perm.target_type,
            "target_id": str(perm.target_id),
            "permission_level": perm.permission_level,
        },
    )


async def list_permissions(
    db: AsyncSession,
    kb_id: uuid.UUID,
    user: User,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[KBPermission], int]:
    """Liệt kê tất cả permissions của KB."""
    kb = await _get_kb_or_404(db, kb_id)
    # Owner hoặc admin mới được xem
    _check_owner(kb, user)

    base = select(KBPermission).where(KBPermission.kb_id == kb_id)

    count_result = await db.execute(select(func.count()).select_from(base.subquery()))
    total = count_result.scalar()

    result = await db.execute(
        base.order_by(KBPermission.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    perms = result.scalars().all()

    return perms, total


# --- Helpers ---

async def _get_kb_or_404(db: AsyncSession, kb_id: uuid.UUID) -> KnowledgeBase:
    result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.is_active.is_(True))
    )
    kb = result.scalar_one_or_none()
    if kb is None:
        raise NotFound("Knowledge Base")
    return kb


def _check_owner(kb: KnowledgeBase, user: User):
    if user.role == "admin":
        return
    if kb.user_id != user.id:
        raise Forbidden("Chỉ owner của Knowledge Base mới có quyền thực hiện thao tác này.")
