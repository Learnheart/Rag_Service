import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.api.v1.router import api_router
from app.core.logging_config import setup_logging
from app.core.middleware import CorrelationIdMiddleware, correlation_id_ctx

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: cấu hình structured logging (multi-level file handlers)
    setup_logging(
        level=settings.LOG_LEVEL,
        fmt=settings.LOG_FORMAT,
        log_dir=settings.LOG_DIR,
        max_bytes=settings.LOG_MAX_SIZE_MB * 1024 * 1024,
        backup_count=settings.LOG_BACKUP_COUNT,
    )

    # Startup: validate JWT secret
    settings.validate_jwt_secret()

    # Startup: khởi tạo MinIO bucket nếu chưa có
    try:
        from app.services.minio_client import ensure_bucket_sync
        ensure_bucket_sync()
    except Exception as e:
        logger.warning(f"MinIO không khả dụng khi khởi động: {e}")
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

# Middleware — thứ tự: Correlation ID (ngoài cùng) → CORS → Rate Limit
app.add_middleware(CorrelationIdMiddleware)

# CORS — sử dụng config thay vì hardcode "*"
_origins = settings.cors_origin_list
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=("*" not in _origins),  # Không dùng credentials với wildcard
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Global Exception Handlers ---

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    """Wrap validation errors vào format chuẩn."""
    return JSONResponse(
        status_code=422,
        content={
            "error_code": "VALIDATION_ERROR",
            "message": "Dữ liệu đầu vào không hợp lệ.",
            "details": {"errors": exc.errors()},
            "correlation_id": correlation_id_ctx.get(""),
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, exc: Exception):
    """Catch-all cho unhandled exceptions — trả format chuẩn."""
    logger.exception(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error_code": "INTERNAL_ERROR",
            "message": "Đã xảy ra lỗi hệ thống. Vui lòng thử lại sau.",
            "details": {},
            "correlation_id": correlation_id_ctx.get(""),
        },
    )


app.include_router(api_router)
