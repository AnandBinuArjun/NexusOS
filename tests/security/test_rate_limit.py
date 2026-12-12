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


class _FakeRedis:
    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.counts: dict[str, int] = {}
        self.ttls: dict[str, int] = {}

    def incr(self, key: str) -> int:
        if self.fail:
            raise ConnectionError("redis down")
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    def expire(self, key: str, seconds: int) -> None:
        self.ttls[key] = seconds

    def ttl(self, key: str) -> int:
        return self.ttls.get(key, 60)


def test_redis_rate_limiter_enforces_quota_and_falls_back_on_outage():
    from app.core.rate_limit import RedisRateLimiter

    fake = _FakeRedis()
    limiter = RedisRateLimiter(fake, max_requests=2, window_seconds=60)
    assert limiter.allow("t1:u1") == (True, 0)
    assert limiter.allow("t1:u1") == (True, 0)
    allowed, retry = limiter.allow("t1:u1")
    assert allowed is False
    assert retry == 60

    # Outage gracefully falls back to local sliding-window limiter.
    broken = RedisRateLimiter(_FakeRedis(fail=True), max_requests=1, window_seconds=60)
    assert broken.allow("t2:u1")[0] is True
    assert broken.allow("t2:u1")[0] is False
