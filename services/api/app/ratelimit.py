"""Per-caller sliding-window rate limit (in-memory, per process). Keyed by the bearer token's hash or client IP."""

from __future__ import annotations

import hashlib
import time
from collections import defaultdict, deque

from fastapi import Request


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque[float]] = defaultdict(deque)

    def _key(self, request: Request) -> str:
        auth = request.headers.get("authorization", "")
        if auth:
            return "t:" + hashlib.sha256(auth.encode()).hexdigest()[:24]
        return "ip:" + (request.client.host if request.client else "unknown")

    def check(self, request: Request) -> int | None:
        """Returns seconds to wait if over the limit, else None."""
        if self.per_minute <= 0:
            return None
        now = time.monotonic()
        q = self.hits[self._key(request)]
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= self.per_minute:
            return int(60 - (now - q[0])) + 1
        q.append(now)
        if len(self.hits) > 10_000:  # bound memory
            self.hits.clear()
        return None
