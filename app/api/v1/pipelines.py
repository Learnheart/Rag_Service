"""API endpoints cho Pipeline Configuration."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.pipeline import (
    IngestionConfigResponse, IngestionConfigUpdate,
    RetrievalConfigResponse, RetrievalConfigUpdate,
)
from app.services import pipeline_config as config_svc

router = APIRouter(
    prefix="/knowledge-bases/{kb_id}/pipelines",
    tags=["Pipeline Config"],
)


@router.get("/ingestion", response_model=IngestionConfigResponse)
async def get_ingestion_config(
    kb_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Lấy config ingestion pipeline của Knowledge Base."""
    return await config_svc.get_ingestion_config(db, kb_id, user)


@router.put("/ingestion", response_model=IngestionConfigResponse)
async def update_ingestion_config(
    kb_id: uuid.UUID,
    req: IngestionConfigUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cập nhật config ingestion pipeline của Knowledge Base."""
    return await config_svc.update_ingestion_config(
        db, kb_id, req.chunking, req.embedding, user,
    )


@router.get("/retrieval", response_model=RetrievalConfigResponse)
async def get_retrieval_config(
    kb_id: uuid.UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Lấy config retrieval pipeline của Knowledge Base."""
    return await config_svc.get_retrieval_config(db, kb_id, user)


@router.put("/retrieval", response_model=RetrievalConfigResponse)
async def update_retrieval_config(
    kb_id: uuid.UUID,
    req: RetrievalConfigUpdate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Cập nhật config retrieval pipeline của Knowledge Base."""
    return await config_svc.update_retrieval_config(
        db, kb_id, req.search, req.reranking, req.llm, user,
    )
