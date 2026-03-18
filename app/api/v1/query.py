"""Query API — sync query endpoint."""

import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.core.rate_limiter import check_rate_limit
from app.database import get_db
from app.models.user import User
from app.services.knowledge_base import get_kb

router = APIRouter(tags=["Query"])


class QueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=5000)
    pipeline_config: dict | None = None


@router.post("/knowledge-bases/{kb_id}/query")
async def query_kb(
    kb_id: uuid.UUID,
    req: QueryRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # Rate limiting
    check_rate_limit(str(user.id), action="query")

    # Kiểm tra quyền truy cập KB
    kb = await get_kb(db, kb_id, user)

    from app.services.retrieval.orchestrator import process_query
    response = await process_query(
        db=db,
        query=req.query,
        kb_id=str(kb.id),
        user_id=str(user.id),
        user_role=user.role,
        config=req.pipeline_config,
    )
    return response
