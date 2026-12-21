"""rain.core.rate_limit and the async password helpers."""
from __future__ import annotations

from rain.core.rate_limit import SlidingWindowLimiter
from rain.core.security import burn_password_check, hash_password, verify_password_async


def test_blocks_after_limit_within_window():
    limiter = SlidingWindowLimiter(limit=3, window_seconds=60)
    for t in (0, 1, 2):
        assert not limiter.is_blocked("a", now=t)
        limiter.hit("a", now=t)
    assert limiter.is_blocked("a", now=3)
    assert not limiter.is_blocked("b", now=3)


def test_old_hits_expire():
    limiter = SlidingWindowLimiter(limit=2, window_seconds=10)
    limiter.hit("a", now=0)
    limiter.hit("a", now=1)
    assert limiter.is_blocked("a", now=5)
    assert not limiter.is_blocked("a", now=11.5)


def test_reset_clears_a_key():
    limiter = SlidingWindowLimiter(limit=1, window_seconds=60)
    limiter.hit("a", now=0)
    assert limiter.is_blocked("a", now=1)
    limiter.reset("a")
    assert not limiter.is_blocked("a", now=1)


def test_key_count_is_bounded(monkeypatch):
    from rain.core import rate_limit

    monkeypatch.setattr(rate_limit, "_MAX_KEYS", 3)
    limiter = SlidingWindowLimiter(limit=5, window_seconds=60)
    for key in "abcd":
        limiter.hit(key, now=0)
    assert set(limiter._hits) == {"b", "c", "d"}


async def test_async_verify_matches_sync():
    stored = hash_password("correct horse battery")
    assert await verify_password_async("correct horse battery", stored)
    assert not await verify_password_async("wrong", stored)


async def test_burn_password_check_runs():
    await burn_password_check("anything")
