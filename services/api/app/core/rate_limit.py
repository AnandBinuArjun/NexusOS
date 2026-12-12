"""Sliding-window & Redis-backed distributed per-tenant / per-client rate limiters.

- `SlidingWindowRateLimiter`: thread-safe in-process limiter for unit tests / single-node local dev.
- `RedisRateLimiter`: distributed limiter using atomic Redis INCR/EXPIRE/TTL with safe
  outage fallback to the local sliding-window limiter (logged as warning).
"""

from __future__ import annotations

import logging
import threading
import time
from collections import deque
from typing import Any

logger = logging.getLogger("nexusos.rate_limit")


class SlidingWindowRateLimiter:
    def __init__(self, *, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._lock = threading.Lock()
        self._buckets: dict[str, deque[float]] = {}

    def allow(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds)."""
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            dq = self._buckets.setdefault(key, deque())
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if len(dq) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - dq[0])))
                return False, retry_after
            dq.append(now)
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


class RedisRateLimiter:
    """Distributed fixed-window rate limiter backed by Redis with safe fallback."""

    def __init__(
        self,
        redis_client: Any,
        *,
        max_requests: int = 120,
        window_seconds: int = 60,
        prefix: str = "nexusos:rl:",
    ) -> None:
        self._redis = redis_client
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.prefix = prefix
        self._fallback = SlidingWindowRateLimiter(max_requests=max_requests, window_seconds=window_seconds)

    def allow(self, key: str) -> tuple[bool, int]:
        namespaced = f"{self.prefix}{key}"
        try:
            count = int(self._redis.incr(namespaced))
            if count == 1:
                self._redis.expire(namespaced, self.window_seconds)
            if count > self.max_requests:
                ttl = int(self._redis.ttl(namespaced))
                return False, max(1, ttl if ttl > 0 else self.window_seconds)
            return True, 0
        except Exception as exc:
            logger.warning("Redis rate limiter unavailable (%s); falling back to in-process limiter.", exc)
            return self._fallback.allow(key)
