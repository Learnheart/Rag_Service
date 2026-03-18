"""Rate limiter dựa trên in-memory sliding window.

Sử dụng Redis nếu khả dụng, fallback sang in-memory cho dev/test.
"""

import time
import logging
from collections import defaultdict

from app.config import settings
from app.core.exceptions import RateLimitExceeded

logger = logging.getLogger(__name__)

# In-memory sliding window store (per-process; production nên dùng Redis)
_request_log: dict[str, list[float]] = defaultdict(list)

# Mapping action → (limit, window_seconds)
ACTION_LIMITS: dict[str, tuple[int, int]] = {
    "query": (settings.QUERY_RATE_PER_MINUTE, 60),
    "upload": (settings.UPLOAD_RATE_PER_MINUTE, 60),
    "login": (settings.LOGIN_RATE_PER_MINUTE, 60),
}


def _cleanup_old_entries(key: str, window_seconds: int) -> None:
    """Xóa entries cũ hơn window."""
    now = time.time()
    cutoff = now - window_seconds
    _request_log[key] = [t for t in _request_log[key] if t > cutoff]


def get_action_for_path(method: str, path: str) -> str | None:
    """Map HTTP method + path → rate limit action. None = không limit."""
    if "/query" in path and method == "POST":
        return "query"
    if "/upload" in path and method == "POST":
        return "upload"
    if "/auth/login" in path and method == "POST":
        return "login"
    return None


def check_rate_limit(
    user_id: str,
    action: str = "query",
    limit: int | None = None,
    window_seconds: int = 60,
) -> None:
    """Kiểm tra rate limit cho user. Raise RateLimitExceeded nếu vượt giới hạn."""
    if limit is None:
        action_config = ACTION_LIMITS.get(action)
        if action_config:
            limit, window_seconds = action_config
        else:
            limit = settings.QUERY_RATE_PER_MINUTE

    key = f"{action}:{user_id}"
    _cleanup_old_entries(key, window_seconds)

    if len(_request_log[key]) >= limit:
        raise RateLimitExceeded(limit, window_seconds)

    _request_log[key].append(time.time())


def get_rate_limit_info(user_id: str, action: str = "query") -> dict:
    """Trả thông tin rate limit hiện tại cho response headers."""
    action_config = ACTION_LIMITS.get(action)
    if not action_config:
        return {"limit": 0, "remaining": 0, "reset": 0}

    limit, window_seconds = action_config
    key = f"{action}:{user_id}"
    _cleanup_old_entries(key, window_seconds)

    remaining = max(0, limit - len(_request_log[key]))
    # Reset time: khi entry cũ nhất hết hạn
    if _request_log[key]:
        reset = int(_request_log[key][0] + window_seconds)
    else:
        reset = int(time.time() + window_seconds)

    return {"limit": limit, "remaining": remaining, "reset": reset}


def reset_rate_limit(user_id: str, action: str = "query") -> None:
    """Reset rate limit cho user (dùng trong testing)."""
    key = f"{action}:{user_id}"
    _request_log.pop(key, None)


def clear_all_rate_limits() -> None:
    """Clear tất cả rate limits (dùng trong testing)."""
    _request_log.clear()
