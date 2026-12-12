"""Security tests for sliding-window per-tenant rate limiting."""

from __future__ import annotations

from app.core.rate_limit import SlidingWindowRateLimiter


def test_rate_limiter_enforces_quota_and_isolates_keys():
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    assert limiter.allow("tenant-a")[0] is True
    assert limiter.allow("tenant-a")[0] is True
    assert limiter.allow("tenant-a")[0] is True

    allowed, retry_after = limiter.allow("tenant-a")
    assert allowed is False
    assert retry_after >= 1

    # Different tenant bucket is unaffected.
    assert limiter.allow("tenant-b")[0] is True
