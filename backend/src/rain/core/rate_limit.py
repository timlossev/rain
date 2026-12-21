"""In-process sliding-window rate limiting for the sign-in and
password-reset forms.

Each web process keeps its own counters, so with N web replicas the
effective limit is N times the configured one. That still turns an
online password-guessing run from thousands of tries a minute into a
handful, which is the point.
"""
from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field

# Upper bound on tracked keys per limiter; the oldest are dropped first.
_MAX_KEYS = 50_000


@dataclass
class SlidingWindowLimiter:
    """Allows at most `limit` hits per key within `window_seconds`."""

    limit: int
    window_seconds: float
    _hits: dict[str, deque[float]] = field(default_factory=dict)

    def _recent(self, key: str, now: float) -> deque[float]:
        hits = self._hits.get(key)
        if hits is None:
            return deque()
        cutoff = now - self.window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if not hits:
            del self._hits[key]
        return hits

    def is_blocked(self, key: str, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        return len(self._recent(key, now)) >= self.limit

    def hit(self, key: str, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        hits = self._recent(key, now)
        if key not in self._hits:
            if len(self._hits) >= _MAX_KEYS:
                self._hits.pop(next(iter(self._hits)))
            self._hits[key] = hits
        hits.append(now)

    def reset(self, key: str) -> None:
        self._hits.pop(key, None)

    def clear(self) -> None:
        self._hits.clear()


# Failed sign-ins: per account and per client address.
login_failures_by_email = SlidingWindowLimiter(limit=10, window_seconds=15 * 60)
login_failures_by_ip = SlidingWindowLimiter(limit=50, window_seconds=15 * 60)

# Password-reset requests: per account and per client address.
reset_requests_by_email = SlidingWindowLimiter(limit=5, window_seconds=60 * 60)
reset_requests_by_ip = SlidingWindowLimiter(limit=20, window_seconds=60 * 60)


def client_address(request) -> str:
    """The caller's address as uvicorn resolved it (proxy headers are
    honored only from FORWARDED_ALLOW_IPS)."""
    client = getattr(request, "client", None)
    return client.host if client and client.host else "unknown"
