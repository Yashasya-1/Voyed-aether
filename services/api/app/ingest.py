"""Shared acquisition layer for the API: one HTTP client (cache, rate limits, log) and one adapter set.

Ingestion records are kept in memory and, when the service-role key is configured, persisted to
public.ingestion_runs so the data-source monitor survives restarts. A source is reported operational
only after a successful retrieval has actually been recorded.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from aether_ingest import ADAPTERS, NOT_INTEGRATED, HttpClient, HttpConfig, build_adapters
from aether_ingest.model import DataBundle
from aether_ingest.net import IngestionRecord

from .config import get_settings

log = logging.getLogger("aether.api.ingest")
_state: dict[str, Any] = {"http": None, "adapters": None, "transport": None}
_pending: set[asyncio.Task] = set()


def _credentials() -> dict[str, str]:
    s = get_settings()
    return {"FIRMS_MAP_KEY": s.firms_map_key.get_secret_value()} if s.firms_map_key else {}


def http_client() -> HttpClient:
    if _state["http"] is None:
        s = get_settings()
        cfg = HttpConfig(timeout_s=s.http_timeout_s, retries=s.http_retries, user_agent=s.user_agent,
                         cache_max_bytes=s.http_cache_max_mb * 1024 * 1024)
        client = HttpClient(cfg, transport=_state["transport"])
        client.sink = _persist
        _state["http"] = client
    return _state["http"]


def adapters() -> dict:
    if _state["adapters"] is None:
        _state["adapters"] = build_adapters(http_client(), _credentials())
    return _state["adapters"]


def reset(transport: httpx.AsyncBaseTransport | None = None) -> None:
    """Testing hook: rebuild with an injected transport."""
    _state.update(http=None, adapters=None, transport=transport)


def _persist(rec: IngestionRecord) -> None:
    s = get_settings()
    if not (s.supabase_url and s.supabase_service_role_key) or rec.status == "cached":
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return

    async def write():
        key = s.supabase_service_role_key.get_secret_value()
        from . import supabase_rest
        try:
            async with httpx.AsyncClient(timeout=5, transport=supabase_rest._transport) as c:
                await c.post(f"{s.supabase_url.rstrip('/')}/rest/v1/ingestion_runs",
                             headers={"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "return=minimal"},
                             json={"source_id": rec.source_id, "url": rec.url, "started_at": rec.started_at.isoformat(), "latency_ms": rec.latency_ms,
                                   "status": rec.status, "http_status": rec.http_status, "bytes": rec.bytes, "error": rec.error})
        except httpx.HTTPError as exc:
            log.warning("could not persist ingestion record: %s", exc)
    t = loop.create_task(write())
    _pending.add(t)
    t.add_done_callback(_pending.discard)


def source_status(window_h: int = 24) -> list[dict[str, Any]]:
    """Status per adapter from this process's ingestion log (never inferred)."""
    log_entries = list(http_client().log)
    now = datetime.now(UTC)
    out = []
    for sid, cls in ADAPTERS.items():
        recs = [r for r in log_entries if r.source_id == sid and r.status != "cached"]
        oks = [r for r in recs if r.status == "ok"]
        last_ok = max((r.started_at for r in oks), default=None)
        last_try = max((r.started_at for r in recs), default=None)
        fails = [r for r in recs if r.status in ("failed", "rate_limited")][-5:]
        missing = [n for n in cls.info.requires if n not in _credentials()]
        if missing:
            status = "credentials_missing"
        elif last_ok and (not last_try or last_try == last_ok) and now - last_ok < timedelta(hours=window_h):
            status = "operational"
        elif last_ok and now - last_ok < timedelta(hours=window_h):
            status = "degraded"
        elif recs:
            status = "failing"
        else:
            status = "unverified"   # never contacted by this server process
        lat = [r.latency_ms for r in oks[-20:]]
        out.append({**cls.info.to_dict(), "status": status, "last_successful_retrieval": last_ok.isoformat() if last_ok else None,
                    "last_attempt": last_try.isoformat() if last_try else None, "recent_failures": [r.to_dict() for r in fails],
                    "median_latency_ms": sorted(lat)[len(lat) // 2] if lat else None, "bytes_retrieved": sum(r.bytes for r in oks),
                    "missing_credentials": missing, "rate_limited_recently": any(r.status == "rate_limited" for r in recs[-10:])})
    return out


def not_integrated() -> list[dict]:
    return NOT_INTEGRATED


def bundle_response(b: DataBundle, *, limitations: list[str] | None = None, max_points: int = 5000) -> dict[str, Any]:
    """Serialise a DataBundle into the API's scientific envelope (series per variable, kinds, provenance, freshness)."""
    series: dict[str, Any] = {}
    for o in b.observations:
        s = series.setdefault(o.variable, {"unit": o.unit, "kinds": set(), "index_status": set(), "platforms": set(), "points": []})
        s["kinds"].add(str(o.kind))
        s["index_status"].add(str(o.index_status))
        if o.platform:
            s["platforms"].add(o.platform)
        s["points"].append([o.time.isoformat(), o.value, o.quality])
    for s in series.values():
        if len(s["points"]) > max_points:  # bounded payloads: decimate uniformly (stated in warnings)
            step = len(s["points"]) // max_points + 1
            s["points"] = s["points"][::step]
            b.warnings.append(f"Series decimated to every {step}th sample for transfer.")
        s["kinds"], s["index_status"], s["platforms"] = sorted(s["kinds"]), sorted(s["index_status"]), sorted(s["platforms"])
    fresh = b.freshness()
    kinds = sorted({str(o.kind) for o in b.observations})
    return {"status": fresh["status"], "freshness": fresh, "observation_kinds": kinds, "data": {"series": series},
            "requested_variables": b.requested_variables, "missing_variables": b.missing_variables, "rejected_records": b.rejected_records,
            "provenance": b.provenance.to_dict(), "warnings": b.warnings, "limitations": limitations or []}
