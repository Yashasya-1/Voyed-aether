"""TEST DOUBLE — emulates the subset of Supabase Auth (GoTrue) and the Data API
(PostgREST) that the web app and API use, so the full stack can be exercised
offline. Phase 1/2 tables are emulated in memory (RLS NOT emulated; tested in
database/tests). Phase 3 infrastructure tables, views and RPCs are served by the
PostgREST-compatible shim over a REAL PostgreSQL+PostGIS database with all
migrations and RLS policies when E2E_DATABASE_URL is set (tests/pgrest_shim).
All users/orgs are fixtures."""
from __future__ import annotations

import os
import time
import uuid

import jwt
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

BASE = os.environ.get("FAKE_SUPABASE_URL", "http://127.0.0.1:54321")
SECRET = os.environ["E2E_JWT_SECRET"]
ORG_A = "00000000-0000-4000-a000-00000000000a"
ORG_B = "00000000-0000-4000-b000-00000000000b"
ORG_NAMES = {ORG_A: ("[DEV] Alpha Test Organisation", "dev-alpha"), ORG_B: ("[DEV] Beta Test Organisation", "dev-beta")}
USERS = {
    "admin.alpha@example.com": {"id": "11111111-1111-4111-8111-111111111111", "password": "Correct-Horse-42", "role": "org_admin", "super": False, "org": ORG_A},
    "viewer.alpha@example.com": {"id": "22222222-2222-4222-8222-222222222222", "password": "Viewer-Pass-42", "role": "viewer", "super": False, "org": ORG_A},
    "admin.beta@example.com": {"id": "33333333-3333-4333-8333-333333333333", "password": "Beta-Pass-42", "role": "org_admin", "super": False, "org": ORG_B},
}
PHASE3 = {"infrastructure_assets", "infrastructure_assets_v3", "infrastructure_assets_geo", "asset_parameters", "asset_groups", "asset_group_members",
          "satellite_profiles", "orbital_element_sets", "exposure_records", "operational_thresholds", "vulnerability_parameters",
          "monitoring_configurations", "monitoring_executions", "threshold_exceedance_events", "alerts", "asset_audit_log", "asset_categories",
          # Phase 4 (Earth AI) tables also run against the real database
          "scientific_models", "model_versions", "model_evaluations", "model_artefacts", "training_datasets", "dataset_versions", "scientific_experiments",
          "validation_reports", "hazard_events", "hazard_geometries", "forecast_records", "forecast_uncertainty", "environmental_predictions",
          "infrastructure_exposure_predictions", "analysis_configurations"}
SHIM = None
if os.environ.get("E2E_DATABASE_URL"):
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from pgrest_shim.shim import Shim
    SHIM = Shim(os.environ["E2E_DATABASE_URL"], os.environ.get("E2E_SERVICE_KEY", "e2e-service-key"), SECRET)
SESSIONS: dict[str, dict] = {}   # session_id -> {user, revoked}
REFRESH: dict[str, str] = {}     # refresh_token -> session_id
LOG: list[str] = []
app = FastAPI()
V = {"x-supabase-api-version": "2024-01-01"}


def _err(status: int, code: str, msg: str):
    return JSONResponse({"code": code, "error_code": code, "msg": msg, "message": msg}, status_code=status, headers=V)


def _user_obj(email: str):
    u = USERS[email]
    return {"id": u["id"], "aud": "authenticated", "role": "authenticated", "email": email, "email_confirmed_at": "2026-01-01T00:00:00Z",
            "app_metadata": {"provider": "email"}, "user_metadata": {}, "created_at": "2026-01-01T00:00:00Z"}


def _session(email: str, sid: str | None = None):
    sid = sid or str(uuid.uuid4())
    SESSIONS[sid] = {"email": email, "revoked": False}
    now = int(time.time())
    token = jwt.encode({"sub": USERS[email]["id"], "aud": "authenticated", "role": "authenticated", "email": email, "session_id": sid,
                        "iss": f"{BASE}/auth/v1", "iat": now, "exp": now + 3600, "aal": "aal1"}, SECRET, algorithm="HS256")
    rt = uuid.uuid4().hex
    REFRESH[rt] = sid
    return {"access_token": token, "token_type": "bearer", "expires_in": 3600, "expires_at": now + 3600, "refresh_token": rt, "user": _user_obj(email)}


def _claims(request: Request):
    tok = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    try:
        return jwt.decode(tok, SECRET, algorithms=["HS256"], audience="authenticated")
    except jwt.PyJWTError:
        return None


@app.post("/auth/v1/token")
async def token(request: Request, grant_type: str):
    body = await request.json()
    if grant_type == "password":
        u = USERS.get(str(body.get("email", "")).lower())
        if not u or u["password"] != body.get("password"):
            LOG.append("login_failed")
            return _err(400, "invalid_credentials", "Invalid login credentials")
        LOG.append(f"login:{body['email']}")
        return JSONResponse(_session(body["email"].lower()), headers=V)
    if grant_type == "refresh_token":
        sid = REFRESH.pop(body.get("refresh_token", ""), None)
        if not sid or SESSIONS[sid]["revoked"]:
            return _err(400, "refresh_token_not_found", "Invalid Refresh Token")
        return JSONResponse(_session(SESSIONS[sid]["email"], sid), headers=V)
    return _err(400, "unsupported_grant_type", "unsupported")


@app.get("/auth/v1/user")
async def user(request: Request):
    c = _claims(request)
    if not c:
        return _err(401, "bad_jwt", "invalid JWT")
    if SESSIONS.get(c.get("session_id"), {"revoked": True})["revoked"]:
        return _err(403, "session_not_found", "Session from session_id claim in JWT does not exist")
    return JSONResponse(_user_obj(c["email"]), headers=V)


@app.post("/auth/v1/logout")
async def logout(request: Request):
    c = _claims(request)
    if c and c.get("session_id") in SESSIONS:
        SESSIONS[c["session_id"]]["revoked"] = True
        LOG.append(f"logout:{c['email']}")
    return Response(status_code=204)


@app.get("/auth/v1/health")
async def health():
    return {"name": "fake-gotrue"}


@app.get("/auth/v1/.well-known/jwks.json")
async def jwks():
    return {"keys": []}


@app.get("/__log")
async def log():
    return {"log": LOG}


TABLES: dict[str, list[dict]] = {"analysis_jobs": [], "analysis_results": [], "environmental_detections": [], "ingestion_runs": []}


def _ui_fixture() -> None:
    """Phase 4.6: one COMPLETED analysis with SYNTHETIC, clearly labelled values so the standard results page and the
    printable report can be exercised without live providers. It is a UI fixture, never a scientific result."""
    import math
    days = [f"2024-05-{d:02d}" for d in range(1, 32)]
    t = [round(38 + 5 * math.sin(i / 31 * math.pi), 1) for i in range(31)]
    p = [round(max(0.0, 3 * math.sin(i / 4)), 1) for i in range(31)]
    jid, org = "46000000-0000-4000-a000-000000000001", "00000000-0000-4000-a000-00000000000a"
    TABLES["analysis_jobs"].append({
        "id": jid, "organisation_id": org, "user_id": "11111111-1111-4111-8111-111111111111", "job_type": "atmospheric_point",
        "title": "UI test fixture (synthetic values)", "saved": False, "status": "completed", "attempts": 1, "error": None,
        "input_parameters": {"type": "atmospheric_point", "latitude": 23.18, "longitude": 79.95, "location_name": "Fixture point", "start": "2024-05-01",
                             "end": "2024-05-31", "variables": ["air_temperature_2m_max", "precipitation"], "reference_start_year": 1991, "reference_end_year": 2020},
        "selected_datasets": ["synthetic-test-fixtures"], "queued_at": "2026-01-01T00:00:00Z", "started_at": "2026-01-01T00:00:01Z", "finished_at": "2026-01-01T00:00:30Z"})
    TABLES["analysis_results"].append({"job_id": jid, "organisation_id": org, "data_class": "simulated", "provenance": {"fixture": True}, "created_at": "2026-01-01T00:00:30Z",
        "result": {
            "detections": [{"event_id": "fixture-0001", "event_type": "heat_anomaly", "level": "moderate",
                            "observation_period": {"start": "2024-05-12T00:00:00Z", "end": "2024-05-20T00:00:00Z"},
                            "detection_methodology": "UI TEST FIXTURE — synthetic values, not an observation", "threshold": {"percentile": 95},
                            "supporting_measurements": {"peak": 43.0}, "source_datasets": ["synthetic-test-fixtures"], "data_quality": {"coverage_fraction": 1.0},
                            "scientific_limitations": ["Synthetic fixture for interface tests only."]}],
            "series": {"air_temperature_2m_max": [[d, v] for d, v in zip(days, t, strict=True)], "precipitation": [[d, v] for d, v in zip(days, p, strict=True)]},
            "statistics": {"air_temperature_2m_max": {"min": min(t), "mean": round(sum(t) / 31, 2), "median": sorted(t)[15], "max": max(t), "std": 1.0,
                                                      "percentiles": {"p95": 42.9}, "missing_pct": 0},
                           "precipitation": {"min": 0, "mean": 1.2, "median": 0.8, "max": 3.0, "std": 1.1, "percentiles": {"p95": 2.9}, "missing_pct": 0}},
            "trends": {}, "provenance": {"source": "synthetic-test-fixtures", "note": "UI test fixture"},
            "notes": ["UI TEST FIXTURE: synthetic values generated for interface testing. Not a scientific result."],
            "limitations": ["Synthetic fixture; no real data."]}})


_ui_fixture()
SERVICE = os.environ.get("E2E_SERVICE_KEY", "e2e-service-key")


def _filter(rows, params):
    for k, v in params.items():
        if k in ("select", "order", "limit", "offset"):
            continue
        if v.startswith("eq."):
            rows = [r for r in rows if str(r.get(k)).lower() == v[3:].lower()]
        elif v.startswith("in.(") and v.endswith(")"):   # PostgREST in.(a,b) — needed now that a completed fixture job exists
            allowed = {x.strip().strip('"').lower() for x in v[4:-1].split(",")}
            rows = [r for r in rows if str(r.get(k)).lower() in allowed]
    return rows


async def _shim(request: Request, path: str):
    status, body = SHIM.handle(request.method, path, dict(request.query_params), {k.lower(): v for k, v in request.headers.items()}, await request.body())
    return JSONResponse(body, status_code=status)


@app.api_route("/rest/v1/rpc/{fn}", methods=["POST"])
async def rest_rpc(fn: str, request: Request):
    if SHIM is None:
        return JSONResponse({"message": "rpc not available without E2E_DATABASE_URL"}, status_code=404)
    if fn in ("claim_analysis_jobs", "heartbeat_analysis_job", "recover_expired_analysis_jobs"):
        # analysis_jobs live in memory in this harness, so the database queue cannot see them: legacy worker mode.
        # The durable queue is exercised against real PostgreSQL in services/api/tests/test_phase45_jobs.py.
        return JSONResponse({"code": "PGRST202", "message": "function not found (in-memory jobs)"}, status_code=404)
    return await _shim(request, f"/rest/v1/rpc/{fn}")


@app.api_route("/rest/v1/{table}", methods=["DELETE"])
async def rest_delete(table: str, request: Request):
    if SHIM is not None and table in PHASE3:
        return await _shim(request, f"/rest/v1/{table}")
    return JSONResponse({"message": "not supported"}, status_code=405)


@app.post("/rest/v1/{table}")
async def rest_insert(table: str, request: Request):
    if SHIM is not None and table in PHASE3:
        return await _shim(request, f"/rest/v1/{table}")
    tok = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    row = await request.json()
    if table not in TABLES:
        return JSONResponse({"message": "unknown table"}, status_code=404)
    if table == "analysis_jobs":
        c = _claims(request)
        u = USERS.get(c["email"]) if c else None
        if not u or row.get("organisation_id") != u["org"] or u["role"] not in ("org_admin", "analyst"):
            return JSONResponse({"message": "new row violates row-level security policy"}, status_code=403)
        row = {**row, "id": str(uuid.uuid4()), "status": "queued", "saved": False, "queued_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    elif tok != SERVICE:
        return JSONResponse({"message": "permission denied"}, status_code=403)
    TABLES[table].append(row)
    return JSONResponse([row], status_code=201)


@app.patch("/rest/v1/{table}")
async def rest_patch(table: str, request: Request):
    if SHIM is not None and table in PHASE3:
        return await _shim(request, f"/rest/v1/{table}")
    upd = await request.json()
    tok = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    rows = _filter(TABLES.get(table, []), dict(request.query_params))
    if tok != SERVICE:
        if set(upd) - {"title", "saved"}:
            return JSONResponse({"message": "permission denied"}, status_code=403)
        c = _claims(request)
        if not c or USERS[c["email"]]["role"] not in ("org_admin", "analyst"):
            return []  # RLS: policy hides rows the user may not update → zero rows affected
    for r in rows:
        r.update(upd)
    return rows


@app.get("/rest/v1/{table}")
async def rest(table: str, request: Request):
    if SHIM is not None and table in PHASE3:
        return await _shim(request, f"/rest/v1/{table}")
    c = _claims(request)
    if not c:
        return JSONResponse({"message": "JWT invalid"}, status_code=401)
    email = c["email"]
    u = USERS[email]
    if table == "profiles":
        return [{"id": u["id"], "email": email, "full_name": None, "is_super_admin": u["super"]}]
    if table == "organisation_memberships":
        return [{"organisation_id": u["org"], "user_id": u["id"], "role": u["role"], "organisations": {"name": ORG_NAMES[u["org"]][0], "slug": ORG_NAMES[u["org"]][1]},
                 "profiles": {"email": email, "full_name": None}, "created_at": "2026-01-01T00:00:00Z"}]
    if table == "organisations":
        return [{"id": u["org"], "name": ORG_NAMES[u["org"]][0], "slug": ORG_NAMES[u["org"]][1], "created_at": "2026-01-01T00:00:00Z"}]
    if table in TABLES:
        rows = [r for r in TABLES[table] if r.get("organisation_id") in (u["org"], None)]
        return _filter(rows, dict(request.query_params))[: int(request.query_params.get("limit", 1000))]
    if table == "data_sources":
        return [{"id": "noaa-swpc-kp", "name": "Planetary K-index", "provider": "NOAA SWPC", "integration_status": "experimental", "verified_on": "2026-12-02", "update_frequency": "3-hourly"}]
    return []
