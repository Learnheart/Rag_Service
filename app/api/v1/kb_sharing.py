"""API endpoints cho KB Sharing & Permission management."""

import uuid

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.knowledge_base import KBShareRequest, KBShareResponse
from app.services import kb_sharing as sharing_svc

router = APIRouter(prefix="/knowledge-bases/{kb_id}", tags=["KB Sharing"])


@router.post("/share", status_code=201, response_model=KBShareResponse)
async def share_kb(
    kb_id: uuid.UUID,
    req: KBShareRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Chia sẻ Knowledge Base cho user hoặc group."""
    perm = await sharing_svc.share_kb(db, kb_id, req, user)
    return KBShareResponse(
        id=str(perm.id),
        kb_id=str(perm.kb_id),
        target_type=perm.target_type,
        target_id=str(perm.target_id),
        permission_level=perm.permission_level,
        created_at=perm.created_at.isoformat(),
    )


@router.delete("/share/{share_id}", status_code=204)
async def revoke_share(
    kb_id: uuid.UUID,
    share_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Thu hồi quyền chia sẻ KB."""
    await sharing_svc.revoke_share(db, kb_id, share_id, user)
    return JSONResponse(status_code=204, content=None)


@router.get("/permissions")
async def list_permissions(
    kb_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Liệt kê tất cả permissions của KB."""
    perms, total = await sharing_svc.list_permissions(db, kb_id, user, page, page_size)
    return {
        "items": [
            KBShareResponse(
                id=str(p.id),
                kb_id=str(p.kb_id),
                target_type=p.target_type,
                target_id=str(p.target_id),
                permission_level=p.permission_level,
                created_at=p.created_at.isoformat(),
            )
            for p in perms
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size if total > 0 else 0,
    }
