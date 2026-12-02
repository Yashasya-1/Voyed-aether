"""Shared HTTP layer for all adapters: timeouts, bounded retries with backoff,
per-host rate limiting (honouring Retry-After), TTL caching with a size cap,
credential redaction and an ingestion log."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import re
import time
from collections import OrderedDict, deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode, urlsplit

import httpx

log = logging.getLogger("aether.ingest")


class IngestError(Exception):
    """Base class: never caught and replaced by synthetic data."""


class MissingCredentials(IngestError):
    def __init__(self, source_id: str, names: list[str]):
        super().__init__(f"{source_id} requires credentials that are not configured: {', '.join(names)}")
        self.source_id, self.names = source_id, names


class UpstreamUnavailable(IngestError):
    pass


class RateLimited(UpstreamUnavailable):
    pass


class ValidationFailed(IngestError):
    pass


_SECRET_PATTERNS = [re.compile(r"(api/area/\w+/)([A-Za-z0-9]{16,})"), re.compile(r"((?:key|token|apikey|api_key)=)[^&]+", re.I)]


def redact(url: str) -> str:
    for p in _SECRET_PATTERNS:
        url = p.sub(lambda m: m.group(1) + "***", url)
    return url


@dataclass
class IngestionRecord:
    source_id: str
    url: str
    started_at: datetime
    latency_ms: float
    status: str             # ok | failed | cached | skipped_no_credentials | rate_limited
    http_status: int | None = None
    bytes: int = 0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {**self.__dict__, "started_at": self.started_at.isoformat()}


@dataclass
class HttpConfig:
    timeout_s: float = 20.0
    retries: int = 3
    backoff_base_s: float = 0.75
    user_agent: str = "VoyedAether/0.2 (scientific research platform)"
    cache_max_entries: int = 256
    cache_max_bytes: int = 64 * 1024 * 1024  # bound memory on 8 GB hardware
    min_interval_s: dict[str, float] = field(default_factory=lambda: {
        "celestrak.org": 2.0, "firms.modaps.eosdis.nasa.gov": 1.0, "power.larc.nasa.gov": 1.0,
    })


class HttpClient:
    def __init__(self, config: HttpConfig | None = None, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config or HttpConfig()
        self.transport = transport
        self._cache: OrderedDict[str, tuple[float, float, Any, int, datetime]] = OrderedDict()  # key -> (stored, ttl, payload, size, retrieved_at)
        self._cache_bytes = 0
        self._last_call: dict[str, float] = {}
        self._host_locks: dict[str, asyncio.Lock] = {}
        self.log: deque[IngestionRecord] = deque(maxlen=500)
        self.sink = None  # optional callable(IngestionRecord) for persistent logging

    # ---------------------------------------------------------------- cache
    def _key(self, url: str, params: dict | None, body: Any) -> str:
        raw = url + "?" + urlencode(sorted((params or {}).items())) + json.dumps(body, sort_keys=True, default=str)
        return hashlib.sha256(raw.encode()).hexdigest()

    def _cache_get(self, key: str, allow_expired: bool = False):
        e = self._cache.get(key)
        if not e:
            return None
        stored, ttl, payload, _, retrieved = e
        if not allow_expired and time.monotonic() - stored > ttl:
            return None
        self._cache.move_to_end(key)
        return payload, retrieved

    def _cache_put(self, key: str, ttl: float, payload: Any, size: int, retrieved: datetime):
        if size > self.config.cache_max_bytes // 4:
            return  # never cache very large payloads in memory
        if key in self._cache:
            self._cache_bytes -= self._cache.pop(key)[3]
        self._cache[key] = (time.monotonic(), ttl, payload, size, retrieved)
        self._cache_bytes += size
        while len(self._cache) > self.config.cache_max_entries or self._cache_bytes > self.config.cache_max_bytes:
            _, ev = self._cache.popitem(last=False)
            self._cache_bytes -= ev[3]

    def cache_stats(self) -> dict[str, Any]:
        return {"entries": len(self._cache), "bytes": self._cache_bytes, "max_bytes": self.config.cache_max_bytes}

    def clear(self):
        self._cache.clear()
        self._cache_bytes = 0
        self.log.clear()

    # ---------------------------------------------------------------- request
    async def _respect_rate_limit(self, host: str):
        interval = self.config.min_interval_s.get(host, 0.0)
        lock = self._host_locks.setdefault(host, asyncio.Lock())
        async with lock:
            wait = self._last_call.get(host, 0.0) + interval - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_call[host] = time.monotonic()

    def _record(self, rec: IngestionRecord):
        self.log.append(rec)
        if self.sink:
            try:
                self.sink(rec)
            except Exception:  # noqa: BLE001 — logging must never break acquisition
                log.exception("ingestion sink failed")

    async def request(self, source_id: str, url: str, *, params: dict | None = None, method: str = "GET", json_body: Any = None,
                      ttl_s: float = 0.0, parse: str = "json", serve_stale: bool = True) -> tuple[Any, datetime, bool, str | None]:
        """Returns (payload, retrieved_at, from_cache, stale_error).
        parse: json | text | bytes | raw (dict with content bytes and selected headers)."""
        key = self._key(url, params, json_body)
        full_url = redact(str(httpx.URL(url, params=params or {})))
        if ttl_s > 0:
            hit = self._cache_get(key)
            if hit:
                self._record(IngestionRecord(source_id, full_url, datetime.now(UTC), 0.0, "cached"))
                return hit[0], hit[1], True, None
        host = urlsplit(url).hostname or ""
        last_error = "unknown error"
        started = datetime.now(UTC)
        t0 = time.monotonic()
        status_code = None
        async with httpx.AsyncClient(timeout=self.config.timeout_s, transport=self.transport, follow_redirects=True,
                                     headers={"User-Agent": self.config.user_agent}) as client:
            for attempt in range(max(1, self.config.retries)):
                await self._respect_rate_limit(host)
                try:
                    r = await client.request(method, url, params=params, json=json_body)
                    status_code = r.status_code
                    if r.status_code == 429:
                        retry_after = float(r.headers.get("retry-after", "0") or 0)
                        last_error = f"HTTP 429 rate limited (Retry-After {retry_after:.0f}s)"
                        if retry_after > 30 or attempt == self.config.retries - 1:
                            break
                        await asyncio.sleep(max(retry_after, self.config.backoff_base_s * 2 ** attempt))
                        continue
                    if r.status_code >= 500:
                        raise httpx.HTTPStatusError(f"HTTP {r.status_code}", request=r.request, response=r)
                    if r.status_code >= 400:
                        last_error = f"HTTP {r.status_code}: {r.text[:200]}"
                        break  # client errors are not retried
                    if parse == "json":
                        payload = r.json()
                    elif parse == "text":
                        payload = r.text
                    elif parse == "raw":
                        payload = {"content": r.content, "headers": {k: r.headers[k] for k in ("last-modified", "content-type", "etag") if k in r.headers}}
                    else:
                        payload = r.content
                    size = len(r.content)
                    retrieved = datetime.now(UTC)
                    if ttl_s > 0:
                        self._cache_put(key, ttl_s, payload, size, retrieved)
                    self._record(IngestionRecord(source_id, full_url, started, (time.monotonic() - t0) * 1000, "ok", r.status_code, size))
                    return payload, retrieved, False, None
                except (httpx.HTTPError, ValueError) as exc:
                    last_error = f"{type(exc).__name__}: {exc}"[:300]
                if attempt < self.config.retries - 1:
                    await asyncio.sleep(min(self.config.backoff_base_s * 2 ** attempt, 8.0))
        status = "rate_limited" if status_code == 429 else "failed"
        self._record(IngestionRecord(source_id, full_url, started, (time.monotonic() - t0) * 1000, status, status_code, error=last_error))
        if serve_stale and ttl_s > 0:
            hit = self._cache_get(key, allow_expired=True)
            if hit:
                return hit[0], hit[1], True, last_error
        err_cls = RateLimited if status == "rate_limited" else UpstreamUnavailable
        raise err_cls(f"{source_id}: {last_error}")
