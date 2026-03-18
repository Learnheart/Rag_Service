"""Celery ingestion task — xử lý document qua pipeline."""

import asyncio
import logging

from app.worker import celery_app
from app.database import async_session

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, soft_time_limit=300, time_limit=360)
def process_document_task(self, doc_id: str, pipeline_config: dict | None = None):
    """Celery task: xử lý 1 document qua ingestion pipeline.

    Được gọi từ upload API sau khi document đã được lưu vào MinIO + PostgreSQL.
    Retry logic nằm trong orchestrator (MAX_RETRIES=3), không dùng Celery retry
    để tránh double-counting.
    """
    logger.info(f"[Celery] Bắt đầu xử lý document: {doc_id}")

    try:
        result = asyncio.run(_run_pipeline(doc_id, pipeline_config))
        if result:
            logger.info(f"[Celery] Document {doc_id} xử lý thành công")
        else:
            logger.warning(f"[Celery] Document {doc_id} xử lý thất bại (xem retry_count trong DB)")
        return {"doc_id": doc_id, "success": result}
    except Exception as e:
        logger.error(f"[Celery] Document {doc_id} lỗi nghiêm trọng: {e}")
        return {"doc_id": doc_id, "success": False, "error": str(e)[:500]}


async def _run_pipeline(doc_id: str, pipeline_config: dict | None) -> bool:
    from app.services.pipeline.orchestrator import process_document
    async with async_session() as db:
        try:
            result = await process_document(db, doc_id, pipeline_config)
            return result
        except Exception:
            await db.rollback()
            raise


@celery_app.task
def process_batch_task(doc_ids: list[str], kb_id: str, pipeline_config: dict | None = None):
    """Celery task: xử lý batch documents."""
    logger.info(f"[Celery] Bắt đầu xử lý batch: {len(doc_ids)} documents cho KB {kb_id}")
    from celery import group
    job = group(process_document_task.s(doc_id, pipeline_config) for doc_id in doc_ids)
    result = job.apply_async()
    return {"batch_task_id": result.id, "doc_count": len(doc_ids)}
