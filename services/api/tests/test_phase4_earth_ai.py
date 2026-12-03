"""Phase 4 Earth AI API tests against the REAL database rules (PostgREST-compatible shim over PostgreSQL + PostGIS
with all migrations, policies and seeds). Upstream science services and satellite rasters are SIMULATED and
labelled; these tests prove software behaviour (validation, isolation, persistence, abstention), not science."""
from __future__ import annotations

import asyncio
import math
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from pgrest_shim.pgcluster import Cluster, pg_bin  # noqa: E402

SECRET = "phase4-test-secret-0123456789abcdef0123456789"
SERVICE = "phase4-service-key"
URL = "https://p4.supabase.co"
U = {"admin_a": "91111111-1111-4111-8111-111111111111", "analyst_a": "92222222-2222-4222-8222-222222222222",
     "viewer_a": "93333333-3333-4333-8333-333333333333", "admin_b": "94444444-4444-4444-8444-444444444444"}
ORG_A, ORG_B = "a9aaaaaa-0000-4000-a000-000000000001", "b9bbbbbb-0000-4000-a000-000000000002"
BBOX = [77.0, 28.0, 77.1, 28.1]
pytestmark = pytest.mark.skipif(pg_bin() is None, reason="PostgreSQL server binaries not available")
STATE = {"unimodal": False}


def tok(who: str) -> dict[str, str]:
    now = int(time.time())
    t = jwt.encode({"sub": U[who], "aud": "authenticated", "role": "authenticated", "iss": f"{URL}/auth/v1", "iat": now, "exp": now + 3600},
                   SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {t}"}


IBT = """SID,SEASON,NUMBER,BASIN,SUBBASIN,NAME,ISO_TIME,NATURE,LAT,LON,WMO_WIND,WMO_PRES,WMO_AGENCY,TRACK_TYPE,DIST2LAND
 ,Year, , , , , , ,degrees_north,degrees_east,kts,mb, , ,km
2099150N15088,2099,1,NI,BB,SIMULATED,2099-05-30 00:00:00,TS,27.0,76.0,60,980,newdelhi,main,300
2099150N15088,2099,1,NI,BB,SIMULATED,2099-05-30 06:00:00,TS,28.0,77.0,90,960,newdelhi,main,200
2099150N15088,2099,1,NI,BB,SIMULATED,2099-05-30 12:00:00,TS,29.0,78.0,70,975,newdelhi,main,50
"""


def science(req: httpx.Request) -> httpx.Response:   # SIMULATED upstream services
    u = req.url
    if u.host == "planetarycomputer.microsoft.com" and "/sas/" in u.path:
        return httpx.Response(200, json={"token": "st=SIMULATED&sig=SIMULATED"})
    if u.host == "planetarycomputer.microsoft.com" and u.path.endswith("/search"):
        body = req.read().decode()
        if "jrc-gsw" in body:
            return httpx.Response(200, json={"features": []})
        if "2026-11-18T00:00:00Z/" not in body:   # only the post-event window (starting on the event date) has a scene
            return httpx.Response(200, json={"features": []})
        return httpx.Response(200, json={"features": [{"id": "S1A_SIMULATED_rtc", "bbox": BBOX, "properties": {"datetime": "2026-11-20T00:30:00Z",
                                                       "sat:relative_orbit": 63, "sat:orbit_state": "descending", "platform": "sentinel-1a"},
                                                       "assets": {"vh": {"href": "https://example.invalid/vh.tif"}, "vv": {"href": "https://example.invalid/vv.tif"}}}]})
    if u.host == "api.open-meteo.com":
        keys = u.params["hourly"].split(",")
        past, fd = int(u.params.get("past_days", 0)), int(u.params.get("forecast_days", 3))
        t0 = datetime.now(UTC).replace(minute=0, second=0, microsecond=0) - timedelta(days=past)
        n = (past + fd) * 24
        h = {"time": [(t0 + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)]}
        for k in keys:
            h[k] = [{"temperature_2m": 35 + 12 * (i > n - 30), "cape": 2500.0, "convective_inhibition": -10.0, "wind_speed_500hPa": 20.0,
                     "wind_direction_500hPa": 270.0, "wind_direction_10m": 180.0, "pressure_msl": 1000.0}.get(k, 3.0) for i in range(n)]
        return httpx.Response(200, json={"latitude": 28.05, "longitude": 77.05, "elevation": 210.0, "hourly": h, "hourly_units": {}})
    if u.host == "www.ncei.noaa.gov":
        return httpx.Response(200, text=IBT)
    return httpx.Response(404)


def fake_read(href, bbox, band=1, max_pixels=0):   # SIMULATED Sentinel-1 RTC gamma0 (linear power)
    from aether_engines.earth_observation import raster as R
    from rasterio.transform import from_bounds
    rng = np.random.default_rng(1)
    h = w = 200
    water = np.zeros((h, w), bool)
    water[40:160, 20:100] = True
    db = rng.normal(-15, 1.5, (h, w)) if STATE["unimodal"] else np.where(water, -24.0, -14.0) + rng.normal(0, 1.5, (h, w))
    return R.Raster((10 ** (db / 10)).astype("float32"), from_bounds(*bbox, w, h), "EPSG:4326"), 10.0


@pytest.fixture(scope="module")
def db():
    c = Cluster(port=55448).start()
    users = ",".join(f"('{v}', '{k}@test.local')" for k, v in U.items())
    c.psql(f"""insert into auth.users (id, email) values {users};
      insert into public.organisations (id, name, slug) values ('{ORG_A}', 'Org A (TEST)', 'p4a'), ('{ORG_B}', 'Org B (TEST)', 'p4b');
      insert into public.organisation_memberships (organisation_id, user_id, role) values
        ('{ORG_A}', '{U["admin_a"]}', 'org_admin'), ('{ORG_A}', '{U["analyst_a"]}', 'analyst'), ('{ORG_A}', '{U["viewer_a"]}', 'viewer'),
        ('{ORG_B}', '{U["admin_b"]}', 'org_admin');""")
    yield c
    c.stop()


@pytest.fixture(scope="module")
def client(db, tmp_path_factory):
    from fastapi.testclient import TestClient
    from pgrest_shim.shim import Shim
    mp = pytest.MonkeyPatch()
    for k, v in {"SUPABASE_URL": URL, "SUPABASE_ANON_KEY": "anon", "SUPABASE_JWT_SECRET": SECRET, "SUPABASE_SERVICE_ROLE_KEY": SERVICE,
                 "UPSTREAM_RETRIES": "1", "RATE_LIMIT_PER_MINUTE": "100000", "RASTER_CACHE_DIR": str(tmp_path_factory.mktemp("cache"))}.items():
        mp.setenv(k, v)
    from app import config, earth_ai_service, ingest, supabase_rest
    config.get_settings.cache_clear()
    shim = Shim(db.dsn, SERVICE, SECRET)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.startswith("/rest/v1/"):
            status, body = shim.handle(req.method, req.url.path, dict(req.url.params), {k.lower(): v for k, v in req.headers.items()}, req.content)
            return httpx.Response(status, json=body)
        return httpx.Response(404, json={"message": "not found"})
    supabase_rest.set_transport(httpx.MockTransport(handler))
    ingest.reset(httpx.MockTransport(science))
    mp.setattr(earth_ai_service, "read_decimated", fake_read)
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    supabase_rest.set_transport(None)
    config.get_settings.cache_clear()
    mp.undo()


@pytest.fixture(scope="module")
def road(client):
    body = {"organisation_id": ORG_A, "name": "Test road (SIMULATED)", "category": "highway",
            "geometry": {"type": "LineString", "coordinates": [[76.98, 28.05], [77.12, 28.05]]},
            "thresholds": [{"name": "Heat limit (TEST)", "variable": "air_temperature_2m", "operator": "above", "limit_value": 45.0, "unit": "degC",
                            "min_duration_minutes": 60, "applies_to": "forecast", "source_type": "research_assumption", "source_reference": "test assumption"}]}
    r = client.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    return r.json()["id"]


def submit(client, req: dict, who="analyst_a", org=ORG_A):
    return client.post("/v1/earth-ai/analyses", json={"organisation_id": org, "title": "test", "request": req}, headers=tok(who))


def wait(client, jid, who="analyst_a", timeout=30):
    t0 = time.time()
    while time.time() - t0 < timeout:
        j = client.get(f"/v1/analyses/{jid}", headers=tok(who)).json()
        if j["job"]["status"] in ("completed", "failed", "cancelled"):
            return j
        time.sleep(0.2)
    raise AssertionError("job did not finish")


# ============================================================================= catalogue
def test_engines_require_auth_and_list_status(client):
    assert client.get("/v1/earth-ai/engines").status_code == 401
    r = client.get("/v1/earth-ai/engines", headers=tok("viewer_a")).json()
    assert len(r["engines"]) == 10 and all("status" in e and "evidence" in e for e in r["engines"])


def test_model_registry_from_database_with_real_evaluations(client):
    r = client.get("/v1/earth-ai/models", headers=tok("viewer_a")).json()
    assert r["source"] == "database"
    ids = {m["model_id"]: m for m in r["models"]}
    assert len([m for m in r["models"] if (m.get("scientific_models") or {}).get("phase") == 4]) >= 21
    assert ids["atm001-mos-t2m"]["status"] == "blocked" and ids["fld002-hand-screening"]["status"] == "software_tested"
    ev = client.get("/v1/earth-ai/models/fld001-sar-splitbased-otsu-vh/evaluations", headers=tok("viewer_a")).json()
    ious = [e for e in ev["evaluations"] if e["metric"] == "iou"]
    assert ious and all(e["real_data"] is True and 0 < e["value"] < 1 for e in ious)
    assert any("1 chip" in e["geographic_scope"] for e in ious)                                    # sample chip
    held = [e for e in ious if e.get("split") == "test" and "test events" in e["geographic_scope"]]  # Sen1Floods11 event holdout
    assert held and held[0]["interval_95"] and len(held[0]["interval_95"]) == 2
    assert [e for e in ev["evaluations"] if e["metric"] == "coverage"]
    assert ids["fld001-sar-logistic"]["status"] == "scientifically_evaluated"
    assert client.get("/v1/earth-ai/models/nope/evaluations", headers=tok("viewer_a")).status_code == 404
    assert client.get("/v1/earth-ai/datasets", headers=tok("viewer_a")).json()["versions"]
    assert client.get("/v1/earth-ai/experiments", headers=tok("viewer_a")).json()["experiments"][0]["real_data"] is True
    assert len(client.get("/v1/earth-ai/case-studies", headers=tok("viewer_a")).json()["case_studies"]) >= 6


# ============================================================================= validation & authorisation
@pytest.mark.parametrize("req,msg", [
    ({"type": "flood_detection", "bbox": [77, 28, 78, 29], "event_date": "2026-11-20"}, "square-degree"),
    ({"type": "flood_detection", "bbox": BBOX, "event_date": "2010-01-01"}, "2014-10-01"),
    ({"type": "change_detection", "bbox": [77, 28, 77.1, 28.1], "before_start": "2026-01-01", "before_end": "2026-02-01",
      "after_start": "2026-01-15", "after_end": "2026-03-01"}, "after"),
    ({"type": "data_fusion", "bbox": [77, 28, 77.3, 28.3], "target_time": "2026-11-20T00:00:00Z"}, "square-degree"),
    ({"type": "atmospheric_forecast"}, "asset_id"),
    ({"type": "cyclone", "name": "x;drop"}, "pattern"),
])
def test_request_validation(client, req, msg):
    r = submit(client, req)
    assert r.status_code == 422 and msg in r.text


def test_roles_and_organisations(client):
    req = {"type": "cyclone"}
    assert submit(client, req, "viewer_a").status_code == 403
    assert submit(client, req, "admin_b", ORG_A).status_code == 403


# ============================================================================= flood detection end-to-end
def test_flood_detection_persists_hazard_and_exposure_with_isolation(client, road):
    r = submit(client, {"type": "flood_detection", "bbox": BBOX, "event_date": "2026-11-18"})
    assert r.status_code == 202, r.text
    j = wait(client, r.json()["job"]["id"])
    assert j["job"]["status"] == "completed", j["job"].get("error")
    res = j["results"][0]["result"]
    assert res["status"] == "ok" and res["hazard_type"] == "surface_water"      # no pre-event scene, no permanent-water reference
    assert "No pre-event image" in " ".join(res["limitations"]) and res["polygons"]["features"]
    assert res["explanation"]["sections"]["cannot_determine"]
    exp = [e for e in res["exposure"] if e["asset_id"] == road][0]
    assert exp["status"] == "intersects" and 0 < exp["overlap"]["overlap_fraction"] < 1
    eid = res["hazard_event_id"]
    assert client.get(f"/v1/earth-ai/hazard-events/{eid}", headers=tok("viewer_a")).status_code == 200
    assert client.get(f"/v1/earth-ai/hazard-events/{eid}", headers=tok("admin_b")).status_code == 404
    assert client.get(f"/v1/earth-ai/hazard-events/{eid}/export?format=geojson", headers=tok("admin_b")).status_code == 404
    gj = client.get(f"/v1/earth-ai/hazard-events/{eid}/export?format=geojson", headers=tok("viewer_a"))
    assert gj.status_code == 200 and gj.json()["features"][0]["geometry"]["type"] in ("Polygon", "MultiPolygon")
    assert client.get(f"/v1/earth-ai/hazard-events/{eid}/export?format=csv", headers=tok("viewer_a")).text.startswith("class,area_km2")
    hz = client.get(f"/v1/earth-ai/assets/{road}/hazards", headers=tok("viewer_a")).json()
    assert any(h["intersects"] for h in hz["hazards"]) and hz["exposure_predictions"][0]["exposure_status"] == "intersects"
    assert client.get(f"/v1/earth-ai/assets/{road}/hazards", headers=tok("admin_b")).status_code == 404
    assert client.get(f"/v1/analyses/{j['job']['id']}/files/flood_classes.png", headers=tok("viewer_a")).status_code == 200
    items = client.get("/v1/earth-ai/hazard-events", headers=tok("admin_b")).json()["items"]
    assert all(i["organisation_id"] == ORG_B for i in items)


def test_flood_detection_abstains_on_unimodal_backscatter(client):
    STATE["unimodal"] = True
    try:
        j = wait(client, submit(client, {"type": "flood_detection", "bbox": BBOX, "event_date": "2026-11-18"}).json()["job"]["id"])
    finally:
        STATE["unimodal"] = False
    res = j["results"][0]["result"]
    assert j["job"]["status"] == "completed" and res["status"] == "abstained" and "bimodal" in res["reason"]
    assert "No result was produced" in res["explanation"]["sections"]["what"]


# ============================================================================= forecast exposure, cyclone
def test_atmospheric_forecast_exposure_for_asset(client, road):
    j = wait(client, submit(client, {"type": "atmospheric_forecast", "asset_id": road, "forecast_days": 3}).json()["job"]["id"])
    assert j["job"]["status"] == "completed", j["job"].get("error")
    res = j["results"][0]["result"]
    fe = res["forecast_exposure"]
    assert fe["overall"] == "threshold_exceeded" and fe["potential_arrival_time"] and fe["uncertainty"]["type"] == "none"
    assert res["indicators"]["convective_screen_times"] and "retrieval time" in res["issue_time_basis"]
    hz = client.get(f"/v1/earth-ai/assets/{road}/hazards", headers=tok("viewer_a")).json()
    fr = [f for f in hz["forecast_records"] if f["variable"] == "max_temperature_2m"]
    assert fr and fr[0]["lead_time_hours"] > 0 and fr[0]["status"] == "issued"
    assert any(e["exposure_status"] == "threshold_exceeded" for e in hz["exposure_predictions"])
    other = submit(client, {"type": "atmospheric_forecast", "asset_id": road}, "admin_b", ORG_B)
    assert other.status_code == 404


def test_cyclone_history_and_proximity(client, road):
    j = wait(client, submit(client, {"type": "cyclone", "season": 2099}).json()["job"]["id"])
    res = j["results"][0]["result"]
    assert j["job"]["status"] == "completed" and res["tracks"][0]["name"] == "SIMULATED"
    assert res["asset_proximity"] and res["asset_proximity"][0]["closest_approach_km"] < 20
    assert "does not replace official warnings" in res["statement"]


# ============================================================================= cancel, configurations
def test_cancel_running_job(client, monkeypatch):
    from app import earth_ai_service

    async def slow(p, job):
        await asyncio.sleep(30)
        return {}
    monkeypatch.setitem(earth_ai_service.HANDLERS, "drought", slow)
    jid = submit(client, {"type": "drought", "latitude": 26.9, "longitude": 75.8}).json()["job"]["id"]
    time.sleep(0.3)
    assert client.post(f"/v1/earth-ai/analyses/{jid}/cancel", headers=tok("admin_b")).status_code == 404
    r = client.post(f"/v1/earth-ai/analyses/{jid}/cancel", headers=tok("analyst_a"))
    assert r.status_code == 200 and r.json()["job"]["status"] == "cancelled"
    assert wait(client, jid)["job"]["status"] == "cancelled"
    assert client.post(f"/v1/earth-ai/analyses/{jid}/cancel", headers=tok("analyst_a")).status_code == 409


def test_saved_configurations(client):
    body = {"organisation_id": ORG_A, "name": "Assam AOI", "engine": "flood_detection", "config": {"bbox": [91, 26, 91.2, 26.2]}}
    r = client.post("/v1/earth-ai/configurations", json=body, headers=tok("analyst_a"))
    assert r.status_code == 201
    cid = r.json()["id"]
    assert client.post("/v1/earth-ai/configurations", json=body, headers=tok("analyst_a")).status_code == 409
    assert client.post("/v1/earth-ai/configurations", json=body | {"name": "v"}, headers=tok("viewer_a")).status_code == 403
    assert all(c["id"] != cid for c in client.get("/v1/earth-ai/configurations", headers=tok("admin_b")).json()["items"])
    assert client.delete(f"/v1/earth-ai/configurations/{cid}", headers=tok("admin_b")).status_code == 404
    assert client.delete(f"/v1/earth-ai/configurations/{cid}", headers=tok("analyst_a")).status_code == 200
    _ = math
