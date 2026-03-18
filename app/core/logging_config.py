"""Cấu hình structured logging (JSON) với correlation ID injection."""

import json
import logging
import sys

from app.core.middleware import correlation_id_ctx


class JsonFormatter(logging.Formatter):
    """Formatter xuất log dạng JSON, tự động inject correlation_id."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", None) or correlation_id_ctx.get(""),
        }

        # Merge extra fields (method, path, status, duration_ms, ...)
        for key in ("method", "path", "status", "duration_ms", "user_id", "action",
                     "resource_type", "resource_id", "error_code"):
            val = getattr(record, key, None)
            if val is not None:
                log_entry[key] = val

        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, ensure_ascii=False, default=str)


def setup_logging(level: str = "INFO", fmt: str = "json") -> None:
    """Khởi tạo logging cho toàn bộ ứng dụng."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    # Xóa handlers cũ
    root.handlers.clear()

    handler = logging.StreamHandler(sys.stdout)
    if fmt == "json":
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s | %(message)s"
        ))
    root.addHandler(handler)

    # Giảm noise từ thư viện bên thứ ba
    for noisy in ("uvicorn.access", "httpcore", "httpx", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
