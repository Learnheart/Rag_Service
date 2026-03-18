import logging
import math
import uuid

from fastapi import APIRouter, Depends, Query, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user
from app.database import get_db
from app.models.user import User
from app.schemas.document import DocumentResponse, UploadResponse
from app.services.document import (
    delete_document,
    get_document,
    list_documents,
    list_trash,
    restore_document,
    upload_document,
)
from app.services.knowledge_base import get_kb

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Documents"])


@router.post("/knowledge-bases/{kb_id}/documents/upload", status_code=201)
async def upload_documents(
    kb_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    conflict_strategy: str = Form("skip"),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    kb = await get_kb(db, kb_id, user)

    uploaded = []
    conflicts = []
    for f in files:
        data = await f.read()
        result = await upload_document(
            db, kb, user, f.filename, data, f.content_type or "application/octet-stream", conflict_strategy
        )
        if result is None:
            conflicts.append({
                "filename": f.filename,
                "reason": "File đã tồn tại",
                "options": ["skip", "rename", "replace"],
            })
        elif isinstance(result, dict):
            conflicts.append(result)
        else:
            uploaded.append(result)

    # Trigger ingestion pipeline cho mỗi document đã upload
    ingestion_warning = None
    if uploaded:
        try:
            from app.tasks.ingestion import process_document_task
            for doc in uploaded:
                process_document_task.delay(doc.id)
        except Exception as e:
            logger.warning(f"Celery không khả dụng, documents sẽ ở trạng thái PENDING: {e}")
            ingestion_warning = "Hệ thống xử lý tạm thời không khả dụng. Documents đã upload nhưng chưa được xử lý."

    response = UploadResponse(
        uploaded=[_to_response(d) for d in uploaded],
        conflicts=conflicts,
        request_id=str(uuid.uuid4()),
    )
    if ingestion_warning:
        return {**response.model_dump(), "warning": ingestion_warning}
    return response


@router.get("/knowledge-bases/{kb_id}/documents")
async def list_kb_documents(
    kb_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_kb(db, kb_id, user)  # Kiểm tra quyền truy cập
    docs, total = await list_documents(db, kb_id, page, page_size)
    return {
        "items": [_to_response(d) for d in docs],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


@router.get("/documents/{doc_id}", response_model=DocumentResponse)
async def get_doc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    doc = await get_document(db, doc_id, user)
    return _to_response(doc)


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_doc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await delete_document(db, doc_id, user)


@router.get("/knowledge-bases/{kb_id}/trash")
async def list_kb_trash(
    kb_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_kb(db, kb_id, user)
    docs, total = await list_trash(db, kb_id, page, page_size)
    return {
        "items": [_to_response(d) for d in docs],
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": math.ceil(total / page_size) if total > 0 else 0,
    }


@router.post("/knowledge-bases/{kb_id}/trash/restore")
async def restore_doc(
    kb_id: uuid.UUID,
    doc_ids: list[str],
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await get_kb(db, kb_id, user)
    restored = []
    for doc_id in doc_ids:
        doc = await restore_document(db, doc_id, user)
        restored.append(_to_response(doc))
    return {"restored": restored}


@router.post("/documents/{doc_id}/archive", status_code=200)
async def archive_doc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.lifecycle import archive_document
    doc = await archive_document(db, doc_id, user)
    return _to_response(doc)


@router.post("/documents/{doc_id}/restore-archive", status_code=200)
async def restore_archived_doc(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
):
    from app.services.lifecycle import restore_archived_document
    doc = await restore_archived_document(db, doc_id, user)
    return _to_response(doc)


def _to_response(doc) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        kb_id=str(doc.kb_id),
        filename=doc.filename,
        file_type=doc.file_type,
        file_size=doc.file_size,
        status=doc.status,
        content_type_detected=doc.content_type_detected,
        error_message=doc.error_message,
        error_step=doc.error_step,
        retry_count=doc.retry_count,
        chunk_count=doc.chunk_count,
        created_at=doc.created_at.isoformat(),
        updated_at=doc.updated_at.isoformat(),
    )
