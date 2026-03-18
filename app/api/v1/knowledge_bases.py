import uuid
import math

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.knowledge_base import KBCreateRequest, KBResponse, KBUpdateRequest
from app.services.knowledge_base import create_kb, delete_kb, get_doc_count, get_kb, list_kbs, update_kb

router = APIRouter(prefix="/knowledge-bases", tags=["Knowledge Bases"])


@router.post("", response_model=KBResponse, status_code=201)
async def create_knowledge_base(
    req: KBCreateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await create_kb(db, req, user)
    return _to_response(kb, 0)


@router.get("")
async def list_knowledge_bases(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kbs, total = await list_kbs(db, user, page, page_size)
    items = []
    for kb in kbs:
        doc_count = await get_doc_count(db, kb.id)
        items.append(_to_response(kb, doc_count))
    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


@router.get("/{kb_id}", response_model=KBResponse)
async def get_knowledge_base(
    kb_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await get_kb(db, kb_id, user)
    doc_count = await get_doc_count(db, kb.id)
    return _to_response(kb, doc_count)


@router.put("/{kb_id}", response_model=KBResponse)
async def update_knowledge_base(
    kb_id: uuid.UUID,
    req: KBUpdateRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await update_kb(db, kb_id, req, user)
    doc_count = await get_doc_count(db, kb.id)
    return _to_response(kb, doc_count)


@router.delete("/{kb_id}", status_code=204)
async def delete_knowledge_base(
    kb_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await delete_kb(db, kb_id, user)


def _to_response(kb, doc_count: int) -> KBResponse:
    return KBResponse(
        id=str(kb.id),
        name=kb.name,
        description=kb.description,
        visibility=kb.visibility,
        classification=kb.classification_level,
        owner_id=str(kb.user_id),
        document_count=doc_count,
        created_at=kb.created_at.isoformat(),
        updated_at=kb.updated_at.isoformat(),
    )
