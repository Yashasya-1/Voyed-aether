"""Resilient upstream fetching: timeouts, bounded retries with backoff, TTL
cache, and last-known-good retention (served only with an explicit stale
warning and its original retrieval timestamp)."""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

import httpx

from .config import get_settings

log = logging.getLogger("aether.upstream")


class UpstreamError(Exception):
    pass


class UpstreamClientError(UpstreamError):
    """Non-retryable 4xx response (other than 429)."""


@dataclass
class CacheEntry:
    payload: Any
    retrieved_at: datetime
    stored_monotonic: float


@dataclass
class FetchResult:
    payload: Any
    retrieved_at: datetime
    from_cache: bool
    stale: bool
    error: str | None = None


class UpstreamClient:
    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self._cache: dict[str, CacheEntry] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._transport = transport
        self.last_status: dict[str, dict[str, Any]] = {}

    def _client(self) -> httpx.AsyncClient:
        s = get_settings()
        return httpx.AsyncClient(timeout=s.http_timeout_s, transport=self._transport,
                                 headers={"User-Agent": s.user_agent, "Accept": "application/json"},
                                 follow_redirects=True)

    async def _fetch_json(self, url: str, params: dict[str, Any] | None) -> Any:
        s = get_settings()
        attempts = max(1, s.http_retries)
        last_exc: Exception | None = None
        async with self._client() as client:
            for i in range(attempts):
                try:
                    r = await client.get(url, params=params)
                    if r.status_code == 429 or r.status_code >= 500:
                        raise UpstreamError(f"HTTP {r.status_code}")
                    if r.status_code >= 400:  # client errors are not retried
                        raise UpstreamClientError(f"HTTP {r.status_code}: {r.text[:200]}")
                    return r.json()
                except UpstreamClientError as exc:
                    last_exc = exc
                    break
                except (httpx.HTTPError, UpstreamError, ValueError) as exc:
                    last_exc = exc
                    if i < attempts - 1:
                        await asyncio.sleep(min(0.5 * 2 ** i, 4.0))
        raise UpstreamError(f"{type(last_exc).__name__}: {last_exc}")

    async def get_json(self, key: str, url: str, ttl_s: float, params: dict[str, Any] | None = None) -> FetchResult:
        """Return cached JSON if younger than ttl_s; otherwise fetch. On failure,
        return the last good payload marked stale, or raise UpstreamError."""
        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            entry = self._cache.get(key)
            if entry and time.monotonic() - entry.stored_monotonic < ttl_s:
                return FetchResult(entry.payload, entry.retrieved_at, from_cache=True, stale=False)
            try:
                payload = await self._fetch_json(url, params)
            except UpstreamError as exc:
                log.warning("upstream %s failed: %s", key, exc)
                self.last_status[key] = {"ok": False, "at": datetime.now(UTC).isoformat(), "error": str(exc)}
                if entry:
                    return FetchResult(entry.payload, entry.retrieved_at, from_cache=True, stale=True, error=str(exc))
                raise
            now = datetime.now(UTC)
            self._cache[key] = CacheEntry(payload, now, time.monotonic())
            self.last_status[key] = {"ok": True, "at": now.isoformat()}
            return FetchResult(payload, now, from_cache=False, stale=False)

    def clear(self) -> None:
        self._cache.clear()
        self.last_status.clear()


upstream = UpstreamClient()
