"""Circuit Breaker — bảo vệ external dependencies.

States: CLOSED → OPEN → HALF_OPEN → CLOSED
"""

import time
import logging
from enum import Enum

logger = logging.getLogger(__name__)


class CBState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, name: str, failure_threshold: int = 5, window_seconds: int = 30, recovery_seconds: int = 60):
        self.name = name
        self.failure_threshold = failure_threshold
        self.window_seconds = window_seconds
        self.recovery_seconds = recovery_seconds
        self.state = CBState.CLOSED
        self.failures: list[float] = []
        self.opened_at: float = 0

    @property
    def is_available(self) -> bool:
        if self.state == CBState.CLOSED:
            return True
        if self.state == CBState.OPEN:
            if time.time() - self.opened_at >= self.recovery_seconds:
                self.state = CBState.HALF_OPEN
                logger.info(f"CircuitBreaker[{self.name}]: OPEN → HALF_OPEN")
                return True
            return False
        return True  # HALF_OPEN — cho phép thử 1 request

    def record_success(self):
        if self.state == CBState.HALF_OPEN:
            self.state = CBState.CLOSED
            self.failures.clear()
            logger.info(f"CircuitBreaker[{self.name}]: HALF_OPEN → CLOSED")

    def record_failure(self):
        now = time.time()
        self.failures = [t for t in self.failures if now - t < self.window_seconds]
        self.failures.append(now)

        if self.state == CBState.HALF_OPEN:
            self._open()
        elif len(self.failures) >= self.failure_threshold:
            self._open()

    def _open(self):
        self.state = CBState.OPEN
        self.opened_at = time.time()
        logger.warning(f"CircuitBreaker[{self.name}]: → OPEN (failures={len(self.failures)})")


# Global circuit breakers
cb_milvus = CircuitBreaker("milvus")
cb_elasticsearch = CircuitBreaker("elasticsearch")
cb_reranker = CircuitBreaker("reranker")
cb_llm = CircuitBreaker("llm")
