import asyncio
import io
import logging

from minio import Minio

from app.config import settings

logger = logging.getLogger(__name__)

minio_client = Minio(
    settings.MINIO_ENDPOINT,
    access_key=settings.MINIO_ACCESS_KEY,
    secret_key=settings.MINIO_SECRET_KEY,
    secure=settings.MINIO_SECURE,
)


def ensure_bucket_sync():
    """Tạo bucket nếu chưa tồn tại — gọi lúc startup (sync context)."""
    if not minio_client.bucket_exists(settings.MINIO_BUCKET):
        minio_client.make_bucket(settings.MINIO_BUCKET)


# --- Sync functions (dùng bởi Celery workers hoặc startup) ---

def upload_file(path: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    minio_client.put_object(
        settings.MINIO_BUCKET,
        path,
        io.BytesIO(data),
        length=len(data),
        content_type=content_type,
    )
    return path


def delete_file(path: str):
    minio_client.remove_object(settings.MINIO_BUCKET, path)


def download_file(path: str) -> bytes:
    response = minio_client.get_object(settings.MINIO_BUCKET, path)
    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()


def get_presigned_url(path: str, expires_hours: int = 1) -> str:
    from datetime import timedelta
    return minio_client.presigned_get_object(settings.MINIO_BUCKET, path, expires=timedelta(hours=expires_hours))


# --- Async wrappers (dùng trong FastAPI async context) ---

async def async_upload_file(path: str, data: bytes, content_type: str = "application/octet-stream") -> str:
    return await asyncio.to_thread(upload_file, path, data, content_type)


async def async_delete_file(path: str):
    await asyncio.to_thread(delete_file, path)


async def async_download_file(path: str) -> bytes:
    return await asyncio.to_thread(download_file, path)
