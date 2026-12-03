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
import os
import shutil
import socket
import time
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from aether_engines.atmospheric import env001
from aether_engines.space_weather import sw001
from aether_ingest.model import BBox, GeoPoint
from fastapi import HTTPException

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


async def active_count(rest: SupabaseRest, token: str, user_id: str) -> int:
    """Active (queued or processing) jobs of this user across all API instances, read with the user's own token."""
    try:
        rows = await rest.select(token, "analysis_jobs", {"select": "id", "user_id": f"eq.{user_id}", "status": "in.(queued,processing)", "limit": "50"})
        return max(len(rows), _active[user_id])
    except HTTPException:
        return _active[user_id]


async def insert_job(rest: SupabaseRest, token: str, row: dict) -> dict:
    """Insert a queued job under the user's RLS. An identical active job (same user, type and parameters) is
    refused by the database (Phase 4.5 de-duplication) and reported as 409 with the existing job id."""
    try:
        return (await rest.insert(token, "analysis_jobs", row))[0]
    except HTTPException as exc:
        if exc.status_code != 409:
            raise
        same = await rest.select(token, "analysis_jobs", {"select": "id,status,job_type,input_parameters", "user_id": f"eq.{row['user_id']}",
                                                         "status": "in.(queued,processing)", "job_type": f"eq.{row['job_type']}"})
        existing = next((j["id"] for j in same if j.get("input_parameters") == row["input_parameters"]), None)
        raise HTTPException(409, detail={"code": "duplicate_analysis", "job_id": existing,
                                         "message": "An identical analysis is already queued or running; open it instead of starting another."}) from exc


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


# ----------------------------------------------------------------------------- durable queue (Phase 4.5)
INPROCESS_TYPES = ("atmospheric_point", "space_weather_history", "sentinel2_indices", "flood_detection", "flood_susceptibility", "river_discharge",
                   "atmospheric_forecast", "heatwave", "wildfire", "drought", "cyclone", "change_detection", "data_fusion")
INTERRUPTED_MESSAGE = "Interrupted: the API process restarted or slept before this in-process job finished. Please resubmit."
LEASE_S, HEARTBEAT_S, POLL_S, RECOVER_EVERY_S = 90, 20, 5.0, 60.0
PARTIAL_OUTPUT_TABLES = ("analysis_results", "environmental_detections", "hazard_events", "infrastructure_exposure_predictions",
                         "environmental_predictions", "forecast_records")


class Worker:
    """Database-backed job worker running inside the API process.

    * Jobs are claimed atomically (``claim_analysis_jobs``: FOR UPDATE SKIP LOCKED) with a lease; a heartbeat every
      20 s extends it and returns the job status, so a cancellation made through any API instance stops the task.
    * If the process stops (restart, crash, free-tier spin-down), the lease expires; on the next start — or the next
      periodic sweep of any running instance — ``recover_expired_analysis_jobs`` re-queues the job while retries remain
      (``max_attempts``, default 2) and otherwise fails it with an explicit "Interrupted" error.
    * Re-execution is idempotent: partial outputs a previous attempt may have written are deleted before the retry.
    * Nothing runs while the host is suspended. Queued jobs wait; they are picked up when the API next starts.

    Falls back to the Phase 4 in-process mode (``mode == "legacy"``) when the database lacks the Phase 4.5 queue
    functions (upgrade SQL not applied); /v1/system/status reports which mode is active."""

    def __init__(self):
        self.id = f"api-{socket.gethostname()[:24]}-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.mode = "unknown"
        self.wake: asyncio.Event | None = None
        self.loop_task: asyncio.Task | None = None
        self.last_recovery: dict[str, Any] | None = None
        self.claimed_total = 0

    async def start(self) -> None:
        s = get_settings()
        if not s.supabase_service_role_key:
            self.mode = "disabled (no service role key)"
            return
        self.wake = asyncio.Event()
        try:
            self.last_recovery = await SupabaseRest(s).admin_rpc("recover_expired_analysis_jobs", {"types": list(INPROCESS_TYPES)})
            self.mode = "durable"
        except HTTPException as exc:
            if exc.status_code == 404:           # function missing: database not upgraded to Phase 4.5
                self.mode = "legacy"
                await recover_interrupted_legacy()
            else:
                self.mode = "durable"            # transient error: the loop retries recovery
                log.warning("initial job recovery failed: %s", exc.detail)
        except Exception as exc:  # noqa: BLE001 — start-up must not fail because Supabase is briefly unreachable
            self.mode = "durable"
            log.warning("initial job recovery failed: %s", type(exc).__name__)
        if self.mode == "durable":
            self.loop_task = asyncio.get_running_loop().create_task(self._loop())
        log.info("job worker %s mode=%s", self.id, self.mode)

    async def stop(self) -> None:
        if self.loop_task:
            self.loop_task.cancel()
        for t in list(_running.values()):
            t.cancel()          # leases are not released: they expire, and the job is recovered by the next process

    def nudge(self) -> None:
        if self.wake:
            self.wake.set()

    def status(self) -> dict[str, Any]:
        return {"mode": self.mode, "worker_id": self.id, "running": len(_running), "claimed_since_start": self.claimed_total,
                "last_recovery": self.last_recovery, "lease_seconds": LEASE_S, "heartbeat_seconds": HEARTBEAT_S,
                "memory_mb": round(rss_mb(), 1), "memory_limit_mb": get_settings().worker_max_rss_mb,
                "note": "Jobs run only while this API process is running; queued jobs wait while the host is asleep."}

    async def _loop(self) -> None:
        s = get_settings()
        rest = SupabaseRest(s)
        last_recover = time.monotonic()
        while True:
            try:
                if time.monotonic() - last_recover > RECOVER_EVERY_S:
                    self.last_recovery = await rest.admin_rpc("recover_expired_analysis_jobs", {"types": list(INPROCESS_TYPES)})
                    last_recover = time.monotonic()
                free = s.max_concurrent_jobs - len(_running)
                if free > 0 and rss_mb() < s.worker_max_rss_mb:
                    jobs_ = await rest.admin_rpc("claim_analysis_jobs", {"worker": self.id, "lease_seconds": LEASE_S, "max_jobs": free,
                                                                          "types": list(INPROCESS_TYPES)})
                    for job in jobs_ or []:
                        self.claimed_total += 1
                        t = asyncio.get_running_loop().create_task(self._run(job))
                        _tasks.add(t)
                        _running[job["id"]] = t
                        t.add_done_callback(_tasks.discard)
                elif free > 0:
                    log.warning("not claiming: process memory %.0f MB ≥ limit %d MB", rss_mb(), s.worker_max_rss_mb)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 — the loop must survive transient Supabase errors
                log.warning("job loop error: %s", getattr(exc, "detail", type(exc).__name__))
            try:
                assert self.wake is not None
                await asyncio.wait_for(self.wake.wait(), timeout=POLL_S)
            except TimeoutError:
                pass
            if self.wake:
                self.wake.clear()

    async def _run(self, job: dict) -> None:
        rest = SupabaseRest(get_settings())
        jid = job["id"]
        exec_task = asyncio.get_running_loop().create_task(_execute(job, job["user_id"], worker_id=self.id))

        async def beat():
            while not exec_task.done():
                await asyncio.sleep(HEARTBEAT_S)
                try:
                    st = await rest.admin_rpc("heartbeat_analysis_job", {"job": jid, "worker": self.id, "lease_seconds": LEASE_S})
                except Exception as exc:  # noqa: BLE001 — a missed beat is tolerated; the lease covers several
                    log.warning("heartbeat failed for %s: %s", jid, type(exc).__name__)
                    continue
                if st in ("cancelled", "lost", "missing", "failed", "completed"):
                    log.info("job %s: status %s seen by heartbeat — stopping", jid, st)
                    exec_task.cancel()
                    return
        hb = asyncio.get_running_loop().create_task(beat())
        try:
            await asyncio.gather(exec_task, return_exceptions=True)
        finally:
            hb.cancel()
            _running.pop(jid, None)
            self.nudge()


WORKER = Worker()


def rss_mb() -> float:
    try:
        with open("/proc/self/statm") as f:
            return int(f.read().split()[1]) * os.sysconf("SC_PAGE_SIZE") / 1e6
    except (OSError, ValueError):
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


async def recover_interrupted_legacy() -> int:
    """Legacy (pre-4.5 database): mark in-process jobs left queued/processing by a previous process as failed."""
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


async def recover_interrupted() -> int:     # kept for callers/tests written against Phase 4
    return await recover_interrupted_legacy()


async def _purge_partial(rest: SupabaseRest, jid: str) -> None:
    """Delete outputs an earlier, interrupted attempt of this job may have written (idempotent re-execution)."""
    for t in PARTIAL_OUTPUT_TABLES:
        try:
            await rest.admin_delete(t, {"job_id": f"eq.{jid}"})
        except HTTPException as exc:
            if exc.status_code not in (400, 404):      # table/column absent on older schemas
                raise


# ----------------------------------------------------------------------------- execution
async def _execute(job: dict, user_id: str, worker_id: str | None = None) -> None:
    s = get_settings()
    rest = SupabaseRest(s)
    jid = job["id"]
    own = {"id": f"eq.{jid}", "status": "eq.processing", **({"worker_id": f"eq.{worker_id}"} if worker_id else {})}
    try:
        async with semaphore():
            if worker_id is None:      # legacy mode: mark processing here (durable mode: the claim did it)
                await rest.admin_patch("analysis_jobs", {"id": f"eq.{jid}"}, {"status": "processing", "started_at": datetime.now(UTC).isoformat(), "worker_id": "api-inprocess"})
            elif int(job.get("attempts") or 1) > 1:
                await _purge_partial(rest, jid)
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
            if worker_id:
                for t in ("analysis_results", "environmental_detections"):
                    await rest.admin_delete(t, {"job_id": f"eq.{jid}"})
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
            done = {"status": "completed", "progress": 1, "finished_at": datetime.now(UTC).isoformat(),
                    "result_bytes": len(body), "limitations": result.get("notes", [])[:10]}
            if worker_id:
                done["lease_expires_at"] = None
            await rest.admin_patch("analysis_jobs", own, done)
    except TimeoutError:
        await _fail(rest, jid, {"type": "Timeout", "message": f"Analysis exceeded the {s.job_timeout_s} s limit"}, own)
    except asyncio.CancelledError:
        log.info("job %s stopped (cancelled by user or lease lost)", jid)   # status set by cancel_analysis_job / recovery
    except Exception as exc:  # noqa: BLE001 — every failure is recorded on the job, never hidden
        log.exception("job %s failed", jid)
        await _fail(rest, jid, {"type": type(exc).__name__, "message": str(exc)[:500]}, own)
    finally:
        _active[user_id] = max(0, _active[user_id] - 1)
        if worker_id is None:
            _running.pop(jid, None)
        cleanup_cache()


async def _fail(rest: SupabaseRest, jid: str, err: dict, own: dict | None = None) -> None:
    try:
        await rest.admin_patch("analysis_jobs", own or {"id": f"eq.{jid}"}, {"status": "failed", "error": err, "finished_at": datetime.now(UTC).isoformat()})
    except Exception:  # noqa: BLE001
        log.exception("could not mark job %s failed", jid)


def submit(job: dict, user_id: str) -> None:
    """Hand a freshly inserted (queued) job to the worker: durable mode wakes the claim loop; legacy mode runs it
    directly in this process."""
    _active[user_id] += 1
    if WORKER.mode == "durable":
        _active[user_id] -= 1           # the worker accounts for it once claimed
        WORKER.nudge()
        return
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
