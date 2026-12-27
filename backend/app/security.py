"""Security utilities for Twiggy Genie V2: rate limiting & structured JSON audit logs."""

import json
import logging
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

logger = logging.getLogger("twiggy.audit")


class SlidingWindowRateLimiter:
    """Lightweight in-memory sliding-window limiter for single-instance/dev deployments."""

    def __init__(self, max_requests: int = 60, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, now: float | None = None) -> bool:
        ts = now if now is not None else time.monotonic()
        cutoff = ts - self.window_seconds
        bucket = self._hits[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(ts)
        return True


def emit_audit_event(event: str, *, user_id: str | None = None, outcome: str = "ok", meta: dict | None = None) -> dict:
    """Emit a structured JSON audit record without logging secrets, passwords, or tokens."""
    safe_meta = {
        k: v for k, v in (meta or {}).items()
        if k.lower() not in {"password", "token", "authorization", "api_key", "database_url"}
    }
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "user_id": user_id,
        "outcome": outcome,
        "meta": safe_meta,
    }
    logger.info(json.dumps(record))
    return record
