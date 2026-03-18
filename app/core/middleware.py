"""Middleware: Correlation ID propagation + request logging."""

import uuid
import time
import logging
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

# Context variable cho correlation ID — truy cập được từ mọi nơi trong cùng request
correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="")

logger = logging.getLogger("app.middleware")


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Inject/propagate X-Correlation-ID header cho mọi request."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # Lấy từ header hoặc tạo mới
        incoming = request.headers.get("x-correlation-id")
        if incoming:
            try:
                uuid.UUID(incoming)
                cid = incoming
            except ValueError:
                cid = str(uuid.uuid4())
        else:
            cid = str(uuid.uuid4())

        token = correlation_id_ctx.set(cid)
        start = time.monotonic()
        try:
            response = await call_next(request)
            duration_ms = round((time.monotonic() - start) * 1000, 1)
            response.headers["X-Correlation-ID"] = cid

            # Log request summary (skip health checks)
            if not request.url.path.startswith("/health"):
                logger.info(
                    "request_completed",
                    extra={
                        "method": request.method,
                        "path": request.url.path,
                        "status": response.status_code,
                        "duration_ms": duration_ms,
                        "correlation_id": cid,
                    },
                )
            return response
        finally:
            correlation_id_ctx.reset(token)
