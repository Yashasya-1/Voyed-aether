"""Voyed Aether scientific job worker.

Claims queued `analysis_jobs` one at a time (SELECT … FOR UPDATE SKIP LOCKED
inside `public.claim_next_analysis_job`), runs the registered handler, stores
the result with its data class and provenance, and marks the job completed or
failed. Uses the service-role key and therefore must run server-side only.

Designed so that handlers can later move to dedicated CPU/GPU hosts: a
handler is a pure function (params) -> HandlerResult and the queue lives in
Postgres, so any number of workers can run anywhere.

Run:  SUPABASE_URL=... SUPABASE_SERVICE_ROLE_KEY=... python worker.py
"""

from __future__ import annotations

import logging
import os
import socket
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol

log = logging.getLogger("aether.worker")


@dataclass
class HandlerResult:
    result: dict[str, Any]
    data_class: str
    provenance: dict[str, Any] = field(default_factory=dict)
    limitations: list[str] = field(default_factory=list)


Handler = Callable[[dict[str, Any]], HandlerResult]


def orbital_propagate(params: dict[str, Any]) -> HandlerResult:
    """Propagate a caller-supplied OMM element set (no network access)."""
    from aether_engines.orbital_mechanics import propagation as orb
    omm_record = params.get("omm")
    if not isinstance(omm_record, dict):
        raise ValueError("input_parameters.omm (an OMM JSON object) is required")
    objs, errors = orb.objects_from_omm([omm_record])
    if not objs:
        raise ValueError(f"invalid element set: {errors}")
    start = datetime.fromisoformat(params.get("start") or datetime.now(UTC).isoformat())
    minutes = int(params.get("minutes", 90))
    step = int(params.get("step_s", 60))
    if not (1 <= minutes <= 1440 and 10 <= step <= 3600):
        raise ValueError("minutes must be 1–1440 and step_s 10–3600")
    track = orb.ground_track(objs[0], start, minutes, step)
    return HandlerResult(
        result={"norad_id": objs[0].norad_id, "samples": [[s.time.isoformat(), s.latitude_deg, s.longitude_deg, s.altitude_km] for s in track]},
        data_class="derived", provenance={"model": "sgp4-propagation", "version": "0.1.0", "element_epoch": objs[0].epoch.isoformat()},
        limitations=list(orb.LIMITATIONS),
    )


HANDLERS: dict[str, Handler] = {"orbital.propagate": orbital_propagate}


class JobStore(Protocol):
    def claim(self, worker_id: str) -> dict[str, Any] | None: ...
    def complete(self, job: dict[str, Any], out: HandlerResult) -> None: ...
    def fail(self, job: dict[str, Any], error: dict[str, Any]) -> None: ...


def process_one(store: JobStore, worker_id: str, handlers: dict[str, Handler] = HANDLERS) -> str | None:
    job = store.claim(worker_id)
    if not job or not job.get("id"):
        return None
    handler = handlers.get(job["job_type"])
    try:
        if handler is None:
            raise LookupError(f"no handler registered for job_type '{job['job_type']}'")
        store.complete(job, handler(job.get("input_parameters") or {}))
        return "completed"
    except Exception as exc:
        log.exception("job %s failed", job["id"])
        store.fail(job, {"type": type(exc).__name__, "message": str(exc)})
        return "failed"


class SupabaseJobStore:  # pragma: no cover — exercised against a live project
    def __init__(self, url: str, service_key: str):
        import httpx
        self.c = httpx.Client(base_url=f"{url.rstrip('/')}/rest/v1", timeout=15,
                              headers={"apikey": service_key, "Authorization": f"Bearer {service_key}", "Prefer": "return=representation"})

    def claim(self, worker_id):
        r = self.c.post("/rpc/claim_next_analysis_job", json={"worker": worker_id})
        r.raise_for_status()
        row = r.json()
        return row if row and row.get("id") else None

    def complete(self, job, out):
        self.c.post("/analysis_results", json={"job_id": job["id"], "organisation_id": job["organisation_id"],
                                               "result": out.result, "data_class": out.data_class, "provenance": out.provenance}).raise_for_status()
        self.c.patch("/analysis_jobs", params={"id": f"eq.{job['id']}", "status": "eq.processing"},
                      json={"status": "completed", "progress": 1, "finished_at": datetime.now(UTC).isoformat(),
                            "limitations": out.limitations}).raise_for_status()

    def fail(self, job, error):
        self.c.patch("/analysis_jobs", params={"id": f"eq.{job['id']}"},
                     json={"status": "failed", "error": error, "finished_at": datetime.now(UTC).isoformat()}).raise_for_status()


def main() -> None:  # pragma: no cover
    logging.basicConfig(level=logging.INFO)
    url, key = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        raise SystemExit("SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY are required for the worker.")
    store = SupabaseJobStore(url, key)
    worker_id = f"{socket.gethostname()}-{os.getpid()}"
    idle = float(os.environ.get("WORKER_IDLE_SECONDS", "5"))
    log.info("worker %s started; handlers: %s", worker_id, ", ".join(HANDLERS))
    while True:
        if process_one(store, worker_id) is None:
            time.sleep(idle)


if __name__ == "__main__":  # pragma: no cover
    main()

