"""Test harness. Supabase and upstream science APIs are replaced with
httpx.MockTransport fakes; no network access is needed. All values returned
by the fakes are TEST FIXTURES, not real observations."""

from __future__ import annotations

import json
import time
from collections.abc import Callable

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

TEST_URL = "https://test-project.supabase.co"
TEST_SECRET = "test-only-hs256-secret-not-used-anywhere-else-0123456789"
SERVICE_KEY = "test-service-role-key-SHOULD-NEVER-LEAK"
ANON_KEY = "test-anon-key"

USERS = {
    "super": "44444444-4444-4444-8444-444444444444",
    "admin_a": "11111111-1111-4111-8111-111111111111",
    "viewer_a": "22222222-2222-4222-8222-222222222222",
    "admin_b": "33333333-3333-4333-8333-333333333333",
}
ORG_A = "aaaaaaaa-0000-4000-a000-000000000001"
ORG_B = "bbbbbbbb-0000-4000-a000-000000000002"
MEMBERSHIPS = {
    USERS["admin_a"]: [{"organisation_id": ORG_A, "role": "org_admin"}],
    USERS["viewer_a"]: [{"organisation_id": ORG_A, "role": "viewer"}],
    USERS["admin_b"]: [{"organisation_id": ORG_B, "role": "org_admin"}],
    USERS["super"]: [],
}


def make_token(sub: str, *, exp_offset: int = 3600, aud: str = "authenticated", role: str = "authenticated",
               iss: str | None = None, secret: str = TEST_SECRET) -> str:
    now = int(time.time())
    return jwt.encode({"sub": sub, "aud": aud, "role": role, "iss": iss or f"{TEST_URL}/auth/v1",
                       "iat": now, "exp": now + exp_offset, "email": f"{sub[:4]}@test.local"}, secret, algorithm="HS256")


class FakeSupabase:
    """Emulates the PostgREST behaviour the API depends on (RLS outcome per user)."""

    def __init__(self):
        self.calls: list[httpx.Request] = []
        self.tables: dict[str, list[dict]] = {"analysis_jobs": [], "analysis_results": [], "environmental_detections": [], "ingestion_runs": []}

    def _member(self, sub: str, org: str, roles=("org_admin", "analyst", "viewer")) -> bool:
        return sub == USERS["super"] or any(m["organisation_id"] == org and m["role"] in roles for m in MEMBERSHIPS.get(sub, []))

    def _stateful(self, request: httpx.Request, token: str):
        import uuid
        path = request.url.path.removeprefix("/rest/v1/")
        if path not in self.tables:
            return None
        params = dict(request.url.params)
        is_service = token == SERVICE_KEY
        sub = None if is_service else jwt.decode(token, options={"verify_signature": False})["sub"]
        rows = self.tables[path]
        if request.method == "POST":
            row = json.loads(request.content)
            if path == "analysis_jobs":
                if is_service or not self._member(sub, row["organisation_id"], ("org_admin", "analyst")):
                    return httpx.Response(403, json={"message": "new row violates row-level security policy"})
                row = {**row, "id": str(uuid.uuid4()), "status": "queued", "saved": False, "queued_at": "2026-12-02T00:00:00Z"}
            elif not is_service:
                return httpx.Response(403, json={"message": "permission denied"})
            rows.append(row)
            return httpx.Response(201, json=[row])
        def visible(r):
            return is_service or self._member(sub, r.get("organisation_id"))
        sel = [r for r in rows if visible(r)]
        for k, v in params.items():
            if v.startswith("eq.") and k not in ("select", "order", "limit", "offset"):
                sel = [r for r in sel if str(r.get(k)).lower() == v[3:].lower()]
            elif v.startswith("in.(") and v.endswith(")"):
                allowed = set(v[4:-1].split(","))
                sel = [r for r in sel if str(r.get(k)) in allowed]
        if request.method == "PATCH":
            upd = json.loads(request.content)
            if not is_service:
                if set(upd) - {"title", "saved"}:
                    return httpx.Response(403, json={"message": "permission denied for table"})
                sel = [r for r in sel if self._member(sub, r["organisation_id"], ("org_admin", "analyst"))]
            for r in sel:
                r.update(upd)
            return httpx.Response(200, json=sel)
        return httpx.Response(200, json=sel[: int(params.get("limit", 1000))])

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        if path == "/auth/v1/health":
            return httpx.Response(200, json={"name": "GoTrue"})
        if path == "/auth/v1/invite":
            assert token == SERVICE_KEY
            return httpx.Response(200, json={"id": "99999999-9999-4999-8999-999999999999", "email": json.loads(request.content)["email"]})
        stateful = self._stateful(request, token)
        if stateful is not None:
            return stateful
        if path.rsplit("/", 1)[-1] in ("claim_analysis_jobs", "heartbeat_analysis_job", "recover_expired_analysis_jobs"):
            return httpx.Response(404, json={"code": "PGRST202", "message": "function not found (in-memory jobs: legacy worker mode)"})
        if path.startswith("/rest/v1/") and request.method == "POST":
            assert token == SERVICE_KEY
            return httpx.Response(201, json=[json.loads(request.content)])
        sub = jwt.decode(token, options={"verify_signature": False})["sub"]
        if path == "/rest/v1/profiles":
            return httpx.Response(200, json=[{"is_super_admin": sub == USERS["super"]}])
        if path == "/rest/v1/organisation_memberships":
            return httpx.Response(200, json=MEMBERSHIPS.get(sub, []))
        return httpx.Response(404, json={"message": "not found"})


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", TEST_URL)
    monkeypatch.setenv("SUPABASE_ANON_KEY", ANON_KEY)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", SERVICE_KEY)
    monkeypatch.setenv("UPSTREAM_RETRIES", "2")
    yield monkeypatch


@pytest.fixture
def fake_supabase():
    return FakeSupabase()


@pytest.fixture
def client(env, fake_supabase):
    from app import config, supabase_rest
    from app.upstream import upstream
    config.get_settings.cache_clear()
    supabase_rest.set_transport(httpx.MockTransport(fake_supabase))
    from app import ingest, jobs
    ingest.reset(httpx.MockTransport(science_handler))
    jobs._sem = None
    jobs._active.clear()
    upstream.clear()
    upstream._transport = None
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    supabase_rest.set_transport(None)
    upstream._transport = None
    upstream.clear()
    config.get_settings.cache_clear()


@pytest.fixture
def set_upstream() -> Callable[[Callable[[httpx.Request], httpx.Response]], None]:
    from app.upstream import upstream

    def _set(handler):
        upstream._transport = httpx.MockTransport(handler)
    return _set


FX = __import__("pathlib").Path(__file__).resolve().parents[3] / "engines" / "tests" / "fixtures"
SCIENCE_ROUTES = {
    "noaa-planetary-k-index.json": "swpc_kp_sample.json", "rtsw_wind_1m": "swpc_rtsw_wind_sample.json", "rtsw_mag_1m": "swpc_rtsw_mag_sample.json",
    "xrays-1-day": "swpc_xray_sample.json", "integral-protons": "swpc_protons_sample.json", "xray-flares": "swpc_flares_sample.json",
    "noaa-scales": "swpc_scales_sample.json", "alerts.json": "swpc_alerts_sample.json", "kp.gfz.de": "gfz_kp_2024-05-10_12.json",
    "dst_provisional/2024": "kyoto_dst_202405_excerpt.html", "api.open-meteo.com": "open_meteo_forecast_SIMULATED.json",
    "power.larc.nasa.gov": "nasa_power_SIMULATED.json", "earth-search": "stac_search_SIMULATED.json", "celestrak.org": "celestrak_SIMULATED.json",
}
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 100


def science_handler(req: httpx.Request) -> httpx.Response:
    url = str(req.url)
    if "sdo.gsfc.nasa.gov" in url:
        return httpx.Response(200, content=JPEG, headers={"content-type": "image/jpeg", "last-modified": "Wed, 02 Dec 2026 09:00:00 GMT"})
    if "dst_final" in url:
        return httpx.Response(404)
    for k, f in SCIENCE_ROUTES.items():
        if k in url:
            return httpx.Response(200, content=(FX / f).read_bytes())
    return httpx.Response(404)


def auth(who: str = "admin_a", **kw) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(USERS[who], **kw)}"}
