"""Cấu hình structured logging (JSON) với multi-level file handlers.

Log files:
  logs/app.log       — Tất cả INFO+  (general, rotating)
  logs/error.log     — Chỉ ERROR+    (dễ monitor/alert)
  logs/pipeline.log  — Pipeline ingestion logs (parse→segment→chunk→embed→index)
  logs/audit.log     — Audit actions  (backup cho DB audit table)
  logs/query.log     — Retrieval/query logs (search performance tracking)
  stdout             — Giữ cho container/K8s compatibility
"""

import json
import logging
import logging.handlers
import os
import sys

from app.core.middleware import correlation_id_ctx


# ---------------------------------------------------------------------------
# Formatter
# ---------------------------------------------------------------------------

class JsonFormatter(logging.Formatter):
    """Formatter xuất log dạng JSON, tự động inject correlation_id."""

    # Các extra fields được merge vào JSON output
    _EXTRA_KEYS = (
        "method", "path", "status", "duration_ms",
        "user_id", "action", "resource_type", "resource_id", "error_code",
        "doc_id", "kb_id", "step", "chunk_count",
        "latency_ms", "query", "result_count", "ip_address",
        "search_mode", "embedding_ms", "search_ms", "reranking_ms",
        "llm_generation_ms", "total_ms", "source_count",
    )

    def format(self, record: logging.LogRecord) -> str:
        log_entry: dict = {
            "timestamp": self.formatTime(record, self.datefmt),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "correlation_id": getattr(record, "correlation_id", None)
            or correlation_id_ctx.get(""),
        }

        for key in self._EXTRA_KEYS:
            val = getattr(record, key, None)
            if val is not None:
                log_entry[key] = val

        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = self.formatException(record.exc_info)

        return json.dumps(log_entry, ensure_ascii=False, default=str)


# ---------------------------------------------------------------------------
# Filters — route log records vào đúng file
# ---------------------------------------------------------------------------

class LoggerNameFilter(logging.Filter):
    """Cho phép log từ logger có prefix nằm trong danh sách."""

    def __init__(self, prefixes: list[str]):
        super().__init__()
        self._prefixes = tuple(prefixes)

    def filter(self, record: logging.LogRecord) -> bool:
        return record.name.startswith(self._prefixes)


class AuditFilter(logging.Filter):
    """Nhận diện audit log qua logger name (app.audit) hoặc extra field 'action'."""

    def filter(self, record: logging.LogRecord) -> bool:
        if record.name.startswith("app.audit"):
            return True
        return getattr(record, "action", None) is not None


# ---------------------------------------------------------------------------
# Handler factory
# ---------------------------------------------------------------------------

def _make_rotating_handler(
    filepath: str,
    level: int,
    formatter: logging.Formatter,
    max_bytes: int,
    backup_count: int,
    log_filter: logging.Filter | None = None,
) -> logging.handlers.RotatingFileHandler:
    """Tạo RotatingFileHandler với level và filter tùy chọn."""
    handler = logging.handlers.RotatingFileHandler(
        filepath,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )
    handler.setLevel(level)
    handler.setFormatter(formatter)
    if log_filter:
        handler.addFilter(log_filter)
    return handler


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def setup_logging(
    level: str = "INFO",
    fmt: str = "json",
    log_dir: str = "logs",
    max_bytes: int = 50 * 1024 * 1024,
    backup_count: int = 10,
) -> None:
    """Khởi tạo multi-level logging cho toàn bộ ứng dụng.

    Params:
        level:        Root log level (INFO, DEBUG, WARNING, ...)
        fmt:          "json" hoặc "text"
        log_dir:      Thư mục chứa log files
        max_bytes:    Kích thước tối đa mỗi file trước khi rotate
        backup_count: Số file backup giữ lại
    """
    os.makedirs(log_dir, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    root.handlers.clear()

    # --- Formatter ---
    if fmt == "json":
        formatter = JsonFormatter()
    else:
        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(name)s | %(message)s"
        )

    # 1. Console (stdout) — giữ cho container/K8s
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(getattr(logging, level.upper(), logging.INFO))
    console.setFormatter(formatter)
    root.addHandler(console)

    # 2. app.log — Tất cả INFO+ (general application log)
    root.addHandler(_make_rotating_handler(
        os.path.join(log_dir, "app.log"),
        logging.INFO, formatter, max_bytes, backup_count,
    ))

    # 3. error.log — Chỉ ERROR+ (dễ monitor, grep, alert)
    root.addHandler(_make_rotating_handler(
        os.path.join(log_dir, "error.log"),
        logging.ERROR, formatter, max_bytes, backup_count,
    ))

    # 4. pipeline.log — Ingestion pipeline (parse → index)
    root.addHandler(_make_rotating_handler(
        os.path.join(log_dir, "pipeline.log"),
        logging.DEBUG, formatter, max_bytes, backup_count,
        log_filter=LoggerNameFilter([
            "app.services.pipeline",
            "app.tasks.ingestion",
        ]),
    ))

    # 5. audit.log — Audit actions (backup cho DB audit_logs table)
    root.addHandler(_make_rotating_handler(
        os.path.join(log_dir, "audit.log"),
        logging.INFO, formatter, max_bytes, backup_count,
        log_filter=AuditFilter(),
    ))

    # 6. query.log — Retrieval/query performance tracking
    root.addHandler(_make_rotating_handler(
        os.path.join(log_dir, "query.log"),
        logging.DEBUG, formatter, max_bytes, backup_count,
        log_filter=LoggerNameFilter([
            "app.services.retrieval",
        ]),
    ))

    # --- Giảm noise từ thư viện bên thứ ba ---
    for noisy in ("uvicorn.access", "httpcore", "httpx", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
