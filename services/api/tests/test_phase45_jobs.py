# ruff: noqa: S603, S607, S608 — test harness: SQL built from fixed test UUIDs, run with the local psql
"""Phase 4.5 durable job queue against REAL PostgreSQL (all migrations + RLS) through the PostgREST shim:
worker mode, duplicate prevention, interruption recovery (lease expiry → retry → completion; retries exhausted →
explicit failure), cancellation seen by the heartbeat, idempotent re-execution, and the per-user active limit."""

from __future__ import annotations

import asyncio
import time

import pytest

from .test_phase4_earth_ai import ORG_A, client, db, submit, tok, wait  # noqa: F401 — fixtures re-used (new module-scoped instances)

REQ = {"type": "cyclone", "season": 2099}


def q(db, sql: str) -> str:  # noqa: F811
    """Run SQL as the database owner and return unaligned output."""
    import subprocess
    return subprocess.run(["psql", db.dsn, "-v", "ON_ERROR_STOP=1", "-qAt", "-c", sql], check=True, capture_output=True, text=True).stdout.strip()


def test_worker_runs_in_durable_mode(client):  # noqa: F811
    st = client.get("/v1/system/status", headers=tok("viewer_a")).json()["jobs"]
    assert st["mode"] == "durable" and st["lease_seconds"] >= 60 and "asleep" in st["note"]


def test_duplicate_active_analysis_is_refused_with_existing_id(client, monkeypatch):  # noqa: F811
    from app import earth_ai_service

    async def slow(p, job):
        await asyncio.sleep(5)
        return {"status": "ok"}
    monkeypatch.setitem(earth_ai_service.HANDLERS, "drought", slow)
    req = {"type": "drought", "latitude": 26.9, "longitude": 75.8}
    first = submit(client, req)
    assert first.status_code == 202
    dup = submit(client, req)
    assert dup.status_code == 409
    d = dup.json()["detail"]
    assert d["code"] == "duplicate_analysis" and d["job_id"] == first.json()["job"]["id"]
    assert submit(client, {**req, "latitude": 26.95}).status_code == 202        # different parameters are fine
    assert submit(client, req, "admin_a").status_code == 202                      # another user may run the same analysis


def test_interrupted_job_is_retried_then_completes(client, db):  # noqa: F811
    from app import jobs
    # simulate a job claimed by a worker process that died (lease expired, attempts = 1)
    jid = q(db, f"""insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters, status, worker_id, attempts,
                      started_at, lease_expires_at) values ('{ORG_A}', '92222222-2222-4222-8222-222222222222', 'cyclone',
                      '{{"type": "cyclone", "season": 2099, "_case": "retry"}}', 'processing', 'dead-worker', 1, now() - interval '5 min',
                      now() - interval '1 min') returning id""").splitlines()[0]
    # partial output from the dead attempt must not survive the retry
    q(db, f"""insert into public.analysis_results (job_id, organisation_id, result, data_class) values ('{jid}', '{ORG_A}', '{{"partial": true}}', 'derived')""")
    jobs.WORKER.last_recovery = None
    import app.jobs as J
    J.RECOVER_EVERY_S = 0.0                  # next loop iteration sweeps immediately
    jobs.WORKER.nudge()
    j = wait(client, jid)
    J.RECOVER_EVERY_S = 60.0
    assert j["job"]["status"] == "completed", j["job"].get("error")
    row = q(db, f"select attempts, checkpoint ? 'recovered_at', worker_id <> 'dead-worker' from public.analysis_jobs where id = '{jid}'")
    assert row == "2|t|t"
    assert len(j["results"]) == 1 and "partial" not in j["results"][0]["result"]   # idempotent: stale partial output removed


def test_interrupted_job_without_retries_fails_explicitly(client, db):  # noqa: F811
    import app.jobs as J
    jid = q(db, f"""insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters, status, worker_id, attempts, max_attempts,
                      started_at, lease_expires_at) values ('{ORG_A}', '92222222-2222-4222-8222-222222222222', 'cyclone',
                      '{{"type": "cyclone", "season": 2099, "_case": "exhausted"}}', 'processing', 'dead-worker', 2, 2, now() - interval '5 min',
                      now() - interval '1 min') returning id""").splitlines()[0]
    J.RECOVER_EVERY_S = 0.0
    J.WORKER.nudge()
    j = wait(client, jid)
    J.RECOVER_EVERY_S = 60.0
    assert j["job"]["status"] == "failed" and j["job"]["error"]["type"] == "Interrupted" and not j["results"]


def test_cancellation_reaches_the_worker_through_the_heartbeat(client, db, monkeypatch):  # noqa: F811
    import app.jobs as J
    from app import earth_ai_service
    ran = {"finished": False}

    async def slow(p, job):
        await asyncio.sleep(20)
        ran["finished"] = True
        return {"status": "ok"}
    monkeypatch.setitem(earth_ai_service.HANDLERS, "wildfire", slow)
    monkeypatch.setattr(J, "HEARTBEAT_S", 0.3)
    jid = submit(client, {"type": "wildfire", "bbox": [77.0, 28.0, 77.2, 28.2], "days": 1}).json()["job"]["id"]
    t0 = time.time()
    while q(db, f"select status from public.analysis_jobs where id = '{jid}'") != "processing" and time.time() - t0 < 10:
        time.sleep(0.1)
    # cancel directly in the database (as another API instance would) — the local task is NOT cancelled here
    q(db, f"update public.analysis_jobs set status = 'cancelled', finished_at = now() where id = '{jid}'")
    t0 = time.time()
    while jid in J._running and time.time() - t0 < 10:
        time.sleep(0.1)
    assert jid not in J._running and not ran["finished"]
    assert q(db, f"select status from public.analysis_jobs where id = '{jid}'") == "cancelled"


@pytest.mark.parametrize("n", [3])
def test_active_job_limit_counts_database_jobs(client, db, monkeypatch, n):  # noqa: F811
    from app import earth_ai_service

    async def slow(p, job):
        await asyncio.sleep(10)
        return {"status": "ok"}
    monkeypatch.setitem(earth_ai_service.HANDLERS, "heatwave", slow)
    q(db, "update public.analysis_jobs set status = 'cancelled' where user_id = '91111111-1111-4111-8111-111111111111' and status in ('queued', 'processing')")
    codes = [submit(client, {"type": "heatwave", "latitude": 26.0 + i / 10, "longitude": 75.0}, "admin_a").status_code for i in range(n)]
    assert codes[:2] == [202, 202] and codes[2] == 429
