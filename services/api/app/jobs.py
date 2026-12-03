"""Bounded in-process analysis executor (the honest on-demand alternative to an always-on worker).

* Jobs run only while the API process is alive; a free host that spins down will interrupt them
  (they are then marked failed on next start — no silent loss).
* Concurrency is capped globally and per user; each job has a timeout; raster outputs are written to a
  size-capped, TTL-cleaned local cache.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import logging
import shutil
import time
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from aether_engines.atmospheric import env001
from aether_engines.space_weather import sw001
from aether_ingest.model import BBox, GeoPoint

from . import ingest
from .config import get_settings
from .supabase_rest import SupabaseRest

log = logging.getLogger("aether.jobs")
_sem: asyncio.Semaphore | None = None
_active: dict[str, int] = defaultdict(int)
_tasks: set[asyncio.Task] = set()
_running: dict[str, asyncio.Task] = {}
INDIA = (68.0, 6.0, 98.0, 37.5)


def semaphore() -> asyncio.Semaphore:
    global _sem
    if _sem is None:
        _sem = asyncio.Semaphore(get_settings().max_concurrent_jobs)
    return _sem


def active_for(user_id: str) -> int:
    return _active[user_id]


def cache_dir() -> Path:
    p = Path(get_settings().raster_cache_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def cleanup_cache() -> dict[str, Any]:
    """Delete job folders older than the TTL, then oldest-first until under the size cap."""
    s = get_settings()
    root = cache_dir()
    now = time.time()
    removed = 0
    dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime)
    for d in dirs:
        if now - d.stat().st_mtime > s.raster_cache_ttl_hours * 3600:
            shutil.rmtree(d, ignore_errors=True)
            removed += 1
    dirs = sorted((d for d in root.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime)
    total = sum(f.stat().st_size for d in dirs for f in d.rglob("*") if f.is_file())
    while dirs and total > s.raster_cache_max_mb * 1024 * 1024:
        d = dirs.pop(0)
        total -= sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
        shutil.rmtree(d, ignore_errors=True)
        removed += 1
    return {"removed_dirs": removed, "bytes": total, "max_bytes": s.raster_cache_max_mb * 1024 * 1024}


# ----------------------------------------------------------------------------- handlers
def _daily(b, var):
    return [(o.time.date(), o.value) for o in b.series(var)]


async def run_atmospheric_point(p: dict) -> dict:
    pt = GeoPoint(p["latitude"], p["longitude"])
    start, end = date.fromisoformat(p["start"]), date.fromisoformat(p["end"])
    ref0, ref1 = int(p.get("reference_start_year", 1991)), int(p.get("reference_end_year", 2020))
    variables = p["variables"]
    power = ingest.adapters()["nasa-power"]
    analysis = await power.daily(pt, variables, start, end)
    history = await power.daily(pt, variables, date(ref0, 1, 1), date(ref1, 12, 31))
    in_india = INDIA[0] <= pt.longitude <= INDIA[2] and INDIA[1] <= pt.latitude <= INDIA[3]
    loc = {"latitude": pt.latitude, "longitude": pt.longitude, "name": p.get("location_name")}
    res = env001.analyse(loc, {v: _daily(analysis, v) for v in variables}, {v: _daily(history, v) for v in variables},
                         [f"nasa-power ({analysis.provenance.underlying_system})"], india_plains=in_india)
    res["provenance"] = {"analysis": analysis.provenance.to_dict(), "reference": history.provenance.to_dict(),
                         "reference_period": f"{ref0}–{ref1}"}
    res["missing_variables"] = analysis.missing_variables
    res["warnings"] = analysis.warnings
    if in_india:
        res["notes"].append("IMD plains heat-wave criteria are reported for reference; hill stations use different IMD thresholds.")
    res["series"] = {v: [[d.isoformat(), x] for d, x in _daily(analysis, v)] for v in variables}
    return res


async def run_space_weather_history(p: dict) -> dict:
    start, end = datetime.fromisoformat(p["start"]).astimezone(UTC), datetime.fromisoformat(p["end"]).astimezone(UTC)
    kp_b = await ingest.adapters()["gfz-kp"].kp(start, end)
    months = sorted({(start.year, start.month), (end.year, end.month)})
    dst_obs, dst_prov, status = [], [], ""
    for y, m in months:
        try:
            b = await ingest.adapters()["wdc-kyoto-dst"].month(y, m)
            dst_obs += [(o.time, o.value) for o in b.observations if start <= o.time <= end]
            dst_prov.append(b.provenance.to_dict())
            status = str(b.observations[0].index_status) if b.observations else status
        except Exception as exc:  # noqa: BLE001 — Dst is optional; recorded as missing
            dst_prov.append({"error": str(exc)[:200], "month": f"{y}-{m:02d}"})
    statuses = {str(o.index_status) for o in kp_b.observations}
    res = sw001.analyse(kp=[(o.time, o.value) for o in kp_b.observations], kp_source="gfz-kp",
                        kp_status="definitive" if statuses == {"definitive"} else "provisional",
                        dst=dst_obs, dst_source="wdc-kyoto-dst", dst_status=status)
    res["provenance"] = {"kp": kp_b.provenance.to_dict(), "dst": dst_prov}
    res["series"] = {"kp_index": [[o.time.isoformat(), o.value] for o in kp_b.observations], "dst_index": [[t.isoformat(), v] for t, v in dst_obs]}
    return res


async def run_sentinel2_indices(p: dict, job_id: str) -> dict:
    from aether_engines.earth_observation import raster
    bbox = BBox(*p["bbox"])
    search = await ingest.adapters()["earth-search-s2"].search(bbox, date.fromisoformat(p["start"]), date.fromisoformat(p["end"]), p.get("max_cloud", 20), 5)
    if not search["items"]:
        return {"status": "no_scene", "message": "No Sentinel-2 L2A scene matched the area, period and cloud limit.", "provenance": search["provenance"]}
    item = search["items"][0]
    out = cache_dir() / job_id
    meta = await asyncio.to_thread(raster.process_s2_indices, item, tuple(bbox.as_list()), str(out))
    meta["provenance"] = search["provenance"]
    meta["files"] = sorted(f.name for f in out.iterdir())
    return meta


HANDLERS = {"atmospheric_point": run_atmospheric_point, "space_weather_history": run_space_weather_history}


# ----------------------------------------------------------------------------- recovery
INPROCESS_TYPES = ("atmospheric_point", "space_weather_history", "sentinel2_indices", "flood_detection", "flood_susceptibility", "river_discharge",
                   "atmospheric_forecast", "heatwave", "wildfire", "drought", "cyclone", "change_detection", "data_fusion")
INTERRUPTED_MESSAGE = "Interrupted: the API process restarted or slept before this in-process job finished. Please resubmit."


async def recover_interrupted() -> int:
    """Mark in-process jobs left queued/processing by a previous process as failed (called once at start-up).

    Only job types executed in-process are touched; jobs owned by the separate worker are left alone."""
    s = get_settings()
    if not s.supabase_service_role_key:
        return 0
    rest = SupabaseRest(s)
    filters = {"status": "in.(queued,processing)", "job_type": f"in.({','.join(INPROCESS_TYPES)})"}
    try:
        await rest.admin_patch("analysis_jobs", filters, {"status": "failed", "error": INTERRUPTED_MESSAGE,
                                                          "finished_at": datetime.now(UTC).isoformat()})
        return 1
    except Exception as exc:  # noqa: BLE001 — start-up must not fail because Supabase is briefly unreachable
        log.warning("job recovery skipped: %s", type(exc).__name__)
        return 0


# ----------------------------------------------------------------------------- execution
async def _execute(job: dict, user_id: str) -> None:
    s = get_settings()
    rest = SupabaseRest(s)
    jid = job["id"]
    try:
        async with semaphore():
            await rest.admin_patch("analysis_jobs", {"id": f"eq.{jid}"}, {"status": "processing", "started_at": datetime.now(UTC).isoformat(), "worker_id": "api-inprocess"})
            p = job["input_parameters"]
            from . import earth_ai_service
            if job["job_type"] == "sentinel2_indices":
                coro = run_sentinel2_indices(p, jid)
            elif job["job_type"] in earth_ai_service.HANDLERS:
                coro = earth_ai_service.HANDLERS[job["job_type"]](p, job)
            else:
                coro = HANDLERS[job["job_type"]](p)
            result = await asyncio.wait_for(coro, timeout=s.job_timeout_s)
            body = json.dumps(result, default=str)
            await rest.admin_insert("analysis_results", {"job_id": jid, "organisation_id": job["organisation_id"], "result": json.loads(body),
                                                         "data_class": "derived", "provenance": result.get("provenance", {})})
            for d in result.get("detections", []) or []:
                loc = d.get("location") if isinstance(d.get("location"), dict) else None
                period = d.get("observation_period") or {"start": d.get("start"), "end": d.get("end")}
                await rest.admin_insert("environmental_detections", {
                    "event_key": d["event_id"], "organisation_id": job["organisation_id"], "job_id": jid, "engine": d["engine"], "engine_version": d["engine_version"],
                    "event_type": d["event_type"], "level": d.get("level"),
                    "location": f"SRID=4326;POINT({loc['longitude']} {loc['latitude']})" if loc and "latitude" in loc else None,
                    "period_start": period["start"], "period_end": period["end"], "methodology": d.get("detection_methodology") or d.get("methodology"),
                    "threshold": d.get("threshold", {}), "measurements": d.get("supporting_measurements", {}), "source_datasets": d.get("source_datasets", []),
                    "data_quality": d.get("data_quality", {}), "limitations": d.get("scientific_limitations") or d.get("limitations") or []})
            await rest.admin_patch("analysis_jobs", {"id": f"eq.{jid}"}, {"status": "completed", "progress": 1, "finished_at": datetime.now(UTC).isoformat(),
                                                                          "result_bytes": len(body), "limitations": result.get("notes", [])[:10]})
    except TimeoutError:
        await _fail(rest, jid, {"type": "Timeout", "message": f"Analysis exceeded the {s.job_timeout_s} s limit"})
    except asyncio.CancelledError:
        log.info("job %s cancelled by user", jid)   # status already set to 'cancelled' by the cancel_analysis_job RPC
    except Exception as exc:  # noqa: BLE001 — every failure is recorded on the job, never hidden
        log.exception("job %s failed", jid)
        await _fail(rest, jid, {"type": type(exc).__name__, "message": str(exc)[:500]})
    finally:
        _active[user_id] = max(0, _active[user_id] - 1)
        _running.pop(jid, None)
        cleanup_cache()


async def _fail(rest: SupabaseRest, jid: str, err: dict) -> None:
    try:
        await rest.admin_patch("analysis_jobs", {"id": f"eq.{jid}"}, {"status": "failed", "error": err, "finished_at": datetime.now(UTC).isoformat()})
    except Exception:  # noqa: BLE001
        log.exception("could not mark job %s failed", jid)


def submit(job: dict, user_id: str) -> None:
    _active[user_id] += 1
    t = asyncio.get_running_loop().create_task(_execute(job, user_id))
    _tasks.add(t)
    _running[job["id"]] = t
    t.add_done_callback(_tasks.discard)


def cancel_local(job_id: str) -> bool:
    """Cancel the in-process task (after the database status was set to 'cancelled' under the user's RLS)."""
    t = _running.get(job_id)
    if t and not t.done():
        t.cancel()
        return True
    return False


def results_csv(result: dict) -> str:
    """Flatten time series and detections for download."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["section", "variable_or_event", "time_or_period", "value_or_level", "details"])
    for var, pts in (result.get("series") or {}).items():
        for t, v in pts:
            w.writerow(["series", var, t, "" if v is None else v, ""])
    for d in result.get("detections") or []:
        per = d.get("observation_period") or {"start": d.get("start"), "end": d.get("end")}
        w.writerow(["detection", d.get("event_type"), f"{per.get('start')}/{per.get('end')}", d.get("level") or "",
                    json.dumps(d.get("supporting_measurements", {}), default=str)[:2000]])
    return buf.getvalue()
