"""Service cho Pipeline Configuration management."""

import uuid
import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Forbidden, NotFound
from app.models.knowledge_base import KnowledgeBase
from app.models.pipeline import IngestionPipeline, RetrievalPipeline
from app.models.user import User
from app.schemas.pipeline import (
    ChunkingConfig, EmbeddingConfig, IngestionConfigResponse,
    LLMConfig, RerankConfig, RetrievalConfigResponse, SearchConfig,
)
from app.services.audit import log_action

logger = logging.getLogger(__name__)

# Smart defaults
DEFAULT_INGESTION = {
    "chunking": ChunkingConfig().model_dump(),
    "embedding": EmbeddingConfig().model_dump(),
}

DEFAULT_RETRIEVAL = {
    "search": SearchConfig().model_dump(),
    "reranking": RerankConfig().model_dump(),
    "llm": LLMConfig().model_dump(),
}


async def get_ingestion_config(
    db: AsyncSession, kb_id: uuid.UUID, user: User,
) -> IngestionConfigResponse:
    """Lấy config ingestion pipeline của KB."""
    kb = await _get_kb_with_access(db, kb_id, user)

    pipeline = await _get_active_pipeline(db, IngestionPipeline, kb_id)
    if pipeline:
        config = pipeline.config
        return IngestionConfigResponse(
            kb_id=str(kb_id),
            pipeline_id=str(pipeline.id),
            chunking=ChunkingConfig(**config.get("chunking", {})),
            embedding=EmbeddingConfig(**config.get("embedding", {})),
            updated_at=pipeline.updated_at.isoformat(),
        )

    # Trả smart defaults
    return IngestionConfigResponse(
        kb_id=str(kb_id),
        chunking=ChunkingConfig(),
        embedding=EmbeddingConfig(),
    )


async def update_ingestion_config(
    db: AsyncSession, kb_id: uuid.UUID, chunking: ChunkingConfig | None,
    embedding: EmbeddingConfig | None, user: User,
) -> IngestionConfigResponse:
    """Cập nhật config ingestion pipeline của KB."""
    kb = await _get_kb_with_access(db, kb_id, user, owner_only=True)

    pipeline = await _get_active_pipeline(db, IngestionPipeline, kb_id)

    # Deep merge: giữ giá trị cũ cho fields không được gửi
    if pipeline:
        current = pipeline.config.copy()
    else:
        current = DEFAULT_INGESTION.copy()

    if chunking:
        current["chunking"] = chunking.model_dump()
    if embedding:
        current["embedding"] = embedding.model_dump()

    if pipeline:
        pipeline.config = current
    else:
        pipeline = IngestionPipeline(
            kb_id=kb_id,
            name="default",
            config=current,
            created_by=user.id,
        )
        db.add(pipeline)

    await db.flush()

    changes = {}
    if chunking:
        changes["chunking"] = chunking.model_dump()
    if embedding:
        changes["embedding"] = embedding.model_dump()

    await log_action(
        db, actor=user, action="CONFIG_INGESTION", resource_type="PIPELINE",
        resource_id=str(kb_id), details=changes,
    )

    return IngestionConfigResponse(
        kb_id=str(kb_id),
        pipeline_id=str(pipeline.id),
        chunking=ChunkingConfig(**current.get("chunking", {})),
        embedding=EmbeddingConfig(**current.get("embedding", {})),
        updated_at=pipeline.updated_at.isoformat(),
    )


async def get_retrieval_config(
    db: AsyncSession, kb_id: uuid.UUID, user: User,
) -> RetrievalConfigResponse:
    """Lấy config retrieval pipeline của KB."""
    kb = await _get_kb_with_access(db, kb_id, user)

    pipeline = await _get_active_pipeline(db, RetrievalPipeline, kb_id)
    if pipeline:
        config = pipeline.config
        return RetrievalConfigResponse(
            kb_id=str(kb_id),
            pipeline_id=str(pipeline.id),
            search=SearchConfig(**config.get("search", {})),
            reranking=RerankConfig(**config.get("reranking", {})),
            llm=LLMConfig(**config.get("llm", {})),
            updated_at=pipeline.updated_at.isoformat(),
        )

    return RetrievalConfigResponse(
        kb_id=str(kb_id),
        search=SearchConfig(),
        reranking=RerankConfig(),
        llm=LLMConfig(),
    )


async def update_retrieval_config(
    db: AsyncSession, kb_id: uuid.UUID, search: SearchConfig | None,
    reranking: RerankConfig | None, llm: LLMConfig | None, user: User,
) -> RetrievalConfigResponse:
    """Cập nhật config retrieval pipeline của KB."""
    kb = await _get_kb_with_access(db, kb_id, user, owner_only=True)

    pipeline = await _get_active_pipeline(db, RetrievalPipeline, kb_id)

    if pipeline:
        current = pipeline.config.copy()
    else:
        current = DEFAULT_RETRIEVAL.copy()

    if search:
        current["search"] = search.model_dump()
    if reranking:
        current["reranking"] = reranking.model_dump()
    if llm:
        current["llm"] = llm.model_dump()

    if pipeline:
        pipeline.config = current
    else:
        pipeline = RetrievalPipeline(
            kb_id=kb_id,
            name="default",
            config=current,
            created_by=user.id,
        )
        db.add(pipeline)

    await db.flush()

    changes = {}
    if search:
        changes["search"] = search.model_dump()
    if reranking:
        changes["reranking"] = reranking.model_dump()
    if llm:
        changes["llm"] = llm.model_dump()

    await log_action(
        db, actor=user, action="CONFIG_RETRIEVAL", resource_type="PIPELINE",
        resource_id=str(kb_id), details=changes,
    )

    return RetrievalConfigResponse(
        kb_id=str(kb_id),
        pipeline_id=str(pipeline.id),
        search=SearchConfig(**current.get("search", {})),
        reranking=RerankConfig(**current.get("reranking", {})),
        llm=LLMConfig(**current.get("llm", {})),
        updated_at=pipeline.updated_at.isoformat(),
    )


# --- Helpers ---

async def _get_kb_with_access(
    db: AsyncSession, kb_id: uuid.UUID, user: User, owner_only: bool = False,
) -> KnowledgeBase:
    result = await db.execute(
        select(KnowledgeBase).where(KnowledgeBase.id == kb_id, KnowledgeBase.is_active.is_(True))
    )
    kb = result.scalar_one_or_none()
    if kb is None:
        raise NotFound("Knowledge Base")

    if user.role == "admin":
        return kb
    if owner_only and kb.user_id != user.id:
        raise Forbidden("Chỉ owner của Knowledge Base mới có quyền thay đổi config.")
    if not owner_only and kb.user_id != user.id and kb.visibility != "public":
        raise Forbidden("Bạn không có quyền truy cập Knowledge Base này.")
    return kb


async def _get_active_pipeline(db: AsyncSession, model, kb_id: uuid.UUID):
    result = await db.execute(
        select(model).where(model.kb_id == kb_id, model.is_active.is_(True))
    )
    return result.scalar_one_or_none()
