"""Phase 3 API tests against the REAL database rules.

Supabase's Data API is replaced by a PostgREST-compatible shim over a throwaway PostgreSQL + PostGIS cluster with all
migrations, RLS policies and seeds applied (tests/pgrest_shim). Every request runs as `authenticated` with the caller's
JWT subject, so organisation isolation here is enforced by the production policies, not by a mock.

Upstream science APIs are replaced by SIMULATED responses (clearly labelled); these tests prove software behaviour,
not scientific validity.
"""
from __future__ import annotations

import io
import json
import math
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import jwt
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tests"))
from pgrest_shim.pgcluster import Cluster, pg_bin  # noqa: E402

SECRET = "phase3-test-secret-0123456789abcdef0123456789"
SERVICE = "phase3-service-key"
ANON = "phase3-anon"
URL = "https://p3.supabase.co"
U = {"admin_a": "81111111-1111-4111-8111-111111111111", "analyst_a": "82222222-2222-4222-8222-222222222222",
     "viewer_a": "83333333-3333-4333-8333-333333333333", "admin_b": "84444444-4444-4444-8444-444444444444",
     "super": "85555555-5555-4555-8555-555555555555"}
ORG_A, ORG_B = "a8aaaaaa-0000-4000-a000-000000000001", "b8bbbbbb-0000-4000-a000-000000000002"

pytestmark = pytest.mark.skipif(pg_bin() is None, reason="PostgreSQL server binaries not available")


def tok(who: str) -> dict[str, str]:
    now = int(time.time())
    t = jwt.encode({"sub": U[who], "aud": "authenticated", "role": "authenticated", "iss": f"{URL}/auth/v1", "iat": now, "exp": now + 3600,
                    "email": f"{who}@test.local"}, SECRET, algorithm="HS256")
    return {"Authorization": f"Bearer {t}"}


# ----------------------------------------------------------------------------- SIMULATED upstream science
STATE = {"temp_peak": 47.0, "gfz_up": False}
SIZES: dict[str, int] = {}


def _om_payload(lat: float, lon: float, variables: list[str], past: int, fdays: int) -> dict:
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = (now - timedelta(days=past)).replace(hour=0)
    n = (past + fdays) * 24
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(n)]
    hourly: dict = {"time": times}
    units = {}
    gx, gy = round(lon * 4) / 4, round(lat * 4) / 4          # SIMULATED 0.25° grid snapping
    for v in variables:
        if v == "temperature_2m":
            # SIMULATED diurnal cycle peaking at STATE['temp_peak'] on the last forecast day
            hourly[v] = [30 + 8 * math.sin((i % 24 - 9) / 24 * 2 * math.pi) + (STATE["temp_peak"] - 38) * (i >= n - 24) for i in range(n)]
            units[v] = "°C"
        elif v in ("wind_speed_10m", "wind_gusts_10m"):
            hourly[v] = [5.0 + (i % 7) for i in range(n)]
            units[v] = "m/s"
        elif v == "wind_direction_10m":
            hourly[v] = [270.0 for _ in range(n)]
            units[v] = "°"
        elif v == "visibility":
            hourly[v] = [24000.0 for _ in range(n)]
            units[v] = "m"
        else:
            hourly[v] = [1.0 for _ in range(n)]
            units[v] = {"precipitation": "mm", "relative_humidity_2m": "%", "pressure_msl": "hPa", "shortwave_radiation": "W/m²", "cloud_cover": "%",
                        "soil_temperature_0cm": "°C", "soil_moisture_0_to_1cm": "m³/m³"}.get(v, "")
    return {"latitude": gy, "longitude": gx, "elevation": 300.0, "hourly": hourly, "hourly_units": units}


ISS_OMM = {"OBJECT_NAME": "ISS (ZARYA) [SIMULATED ELEMENTS]", "OBJECT_ID": "1998-067A", "EPOCH": "2026-12-01T12:00:00.000000",
           "MEAN_MOTION": 15.50, "ECCENTRICITY": 0.0004, "INCLINATION": 51.64, "RA_OF_ASC_NODE": 100.0, "ARG_OF_PERICENTER": 50.0,
           "MEAN_ANOMALY": 300.0, "EPHEMERIS_TYPE": 0, "CLASSIFICATION_TYPE": "U", "NORAD_CAT_ID": 25544, "ELEMENT_SET_NO": 999,
           "REV_AT_EPOCH": 1, "BSTAR": 0.0002, "MEAN_MOTION_DOT": 0.0001, "MEAN_MOTION_DDOT": 0}


def science(req: httpx.Request) -> httpx.Response:
    u = req.url
    if u.host == "api.open-meteo.com" and u.path == "/v1/elevation":
        n = len(u.params["latitude"].split(","))
        return httpx.Response(200, json={"elevation": [300.0 + 10 * i for i in range(n)]})        # SIMULATED terrain
    if u.host == "api.open-meteo.com":
        lats = [float(x) for x in u.params["latitude"].split(",")]
        lons = [float(x) for x in u.params["longitude"].split(",")]
        vs = u.params["hourly"].split(",")
        out = [_om_payload(a, b, vs, int(u.params.get("past_days", 1)), int(u.params.get("forecast_days", 3))) for a, b in zip(lats, lons, strict=True)]
        return httpx.Response(200, json=out if len(out) > 1 else out[0])
    if u.host == "celestrak.org":
        if u.params.get("CATNR") == "25544":
            return httpx.Response(200, json=[ISS_OMM])
        return httpx.Response(200, text="No GP data found")
    if u.host == "kp.gfz.de" and not STATE["gfz_up"]:
        return httpx.Response(503)
    return httpx.Response(404)


# ----------------------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def db():
    c = Cluster(port=55447).start()
    users = ",".join(f"('{v}', '{k}@test.local')" for k, v in U.items())
    c.psql(f"""insert into auth.users (id, email) values {users};
      update public.profiles set is_super_admin = true where id = '{U["super"]}';
      insert into public.organisations (id, name, slug) values ('{ORG_A}', 'Org A (TEST)', 'p3a'), ('{ORG_B}', 'Org B (TEST)', 'p3b');
      insert into public.organisation_memberships (organisation_id, user_id, role) values
        ('{ORG_A}', '{U["admin_a"]}', 'org_admin'), ('{ORG_A}', '{U["analyst_a"]}', 'analyst'), ('{ORG_A}', '{U["viewer_a"]}', 'viewer'),
        ('{ORG_B}', '{U["admin_b"]}', 'org_admin');""")
    yield c
    c.stop()


@pytest.fixture(scope="module")
def client(db):
    from fastapi.testclient import TestClient
    from pgrest_shim.shim import Shim
    mp = pytest.MonkeyPatch()
    for k, v in {"SUPABASE_URL": URL, "SUPABASE_ANON_KEY": ANON, "SUPABASE_JWT_SECRET": SECRET, "SUPABASE_SERVICE_ROLE_KEY": SERVICE,
                 "MONITORING_CRON_SECRET": "cron-secret-for-tests", "UPSTREAM_RETRIES": "1", "RATE_LIMIT_PER_MINUTE": "100000"}.items():
        mp.setenv(k, v)
    from app import config, ingest, supabase_rest
    config.get_settings.cache_clear()
    shim = Shim(db.dsn, SERVICE, SECRET)

    def handler(req: httpx.Request) -> httpx.Response:
        if req.url.path.startswith("/rest/v1/"):
            status, body = shim.handle(req.method, req.url.path, dict(req.url.params), {k.lower(): v for k, v in req.headers.items()}, req.content)
            return httpx.Response(status, json=body)
        return httpx.Response(404, json={"message": "not found"})

    supabase_rest.set_transport(httpx.MockTransport(handler))
    ingest.reset(httpx.MockTransport(science))
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    supabase_rest.set_transport(None)
    config.get_settings.cache_clear()
    mp.undo()


SOLAR = {"organisation_id": ORG_A, "name": "Reference solar farm, Bhadla (HYPOTHETICAL BOUNDARY)", "category": "solar_farm",
         "geometry": {"type": "Polygon", "coordinates": [[[71.90, 27.53], [71.95, 27.53], [71.95, 27.56], [71.90, 27.56], [71.90, 27.53]]]},
         "asset_code": "SOL-1", "operational_status": "operational", "criticality": 4,
         "parameters": [{"key": "capacity_mw_dc", "value": 50, "unit": "MW", "provenance": "user_provided"},
                        {"key": "module_temp_coefficient_pct_per_c", "provenance": "unknown"},
                        {"key": "tilt_deg", "value": 25, "unit": "°", "provenance": "engineering_assumption", "source_reference": "Demo assumption: latitude-tilt fixed array"}],
         "thresholds": [{"name": "Ambient temperature limit (DEMONSTRATION)", "variable": "air_temperature_2m", "operator": "above", "limit_value": 45.0,
                         "unit": "degC", "approach_margin": 2.0, "min_duration_minutes": 60, "applies_to": "forecast",
                         "source_type": "research_assumption", "source_reference": "Hypothetical demonstration threshold — not a manufacturer limit"}],
         "monitoring": {"variables": ["air_temperature_2m"], "interval_minutes": 360, "cooldown_minutes": 360}}


@pytest.fixture(scope="module")
def solar(client):
    r = client.post("/v1/infrastructure/assets", json=SOLAR, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    return r.json()


# ============================================================================= registry
def test_categories(client):
    r = client.get("/v1/infrastructure/categories", headers=tok("viewer_a"))
    assert r.status_code == 200 and len(r.json()["types"]) == 39 and "unknown" in r.json()["provenance"]


def test_register_terrestrial_asset_with_provenance(client, solar):
    assert solar["category"] == "solar_farm" and solar["geometry_kind"] == "polygon" and solar["organisation_id"] == ORG_A
    rep = solar["registration_report"]
    assert "module_temp_coefficient_pct_per_c" in rep["engineering_parameters_missing"]
    assert any("Temperature derating" in s for s in rep["analyses_unavailable"])
    d = client.get(f"/v1/infrastructure/assets/{solar['id']}", headers=tok("viewer_a")).json()
    prov = {p["key"]: p["provenance"] for p in d["parameters"]}
    assert prov == {"capacity_mw_dc": "user_provided", "module_temp_coefficient_pct_per_c": "unknown", "tilt_deg": "engineering_assumption"}
    assert d["thresholds"][0]["source_type"] == "research_assumption" and d["monitoring"][0]["interval_minutes"] == 360


@pytest.mark.parametrize("patch,code", [
    ({"parameters": [{"key": "capacity_mw_dc", "value": 5, "unit": "MW", "provenance": "manufacturer_specification"}]}, "invalid_parameters"),
    ({"parameters": [{"key": "capacity_mw_dc", "value": 5, "unit": "MW", "provenance": "unknown"}]}, "invalid_parameters"),
    ({"geometry": {"type": "Point", "coordinates": [27.5, 95.0]}}, "invalid_geometry"),
    ({"category": "telecom_tower", "parameters": []}, "invalid_geometry"),
    ({"category": "building"}, "deprecated_category"),
    ({"thresholds": [{**SOLAR["thresholds"][0], "unit": "K"}]}, "invalid_request"),
    ({"thresholds": [{**SOLAR["thresholds"][0], "source_reference": "  "}]}, "invalid_request"),
])
def test_registration_validation(client, patch, code):
    r = client.post("/v1/infrastructure/assets", json={**SOLAR, "name": "Invalid", "asset_code": None} | patch, headers=tok("analyst_a"))
    assert r.status_code == 422 and r.json()["detail"]["code"] == code, r.text


def test_viewer_cannot_register(client):
    assert client.post("/v1/infrastructure/assets", json={**SOLAR, "name": "V"}, headers=tok("viewer_a")).status_code == 403


def test_line_asset_terrain_gradient(client):
    body = {"organisation_id": ORG_A, "name": "Gradient road (TEST LINE)", "category": "highway",
            "geometry": {"type": "LineString", "coordinates": [[75.80, 26.90], [76.40, 27.00]]}}
    a = client.post("/v1/infrastructure/assets", json=body, headers=tok("admin_a")).json()
    e = client.post(f"/v1/infrastructure/assets/{a['id']}/exposure", json={}, headers=tok("admin_a")).json()["exposure"]
    assert e["sampling"]["points_requested"] >= 5 and e["terrain"]["mean_abs_gradient_pct"] > 0
    assert e["variables"]["precipitation"]["points_total"] == e["sampling"]["distinct_grid_cells"]


def test_line_asset_and_geodesic_report(client):
    body = {"organisation_id": ORG_A, "name": "NH-48 section (TEST LINE)", "category": "highway",
            "geometry": {"type": "LineString", "coordinates": [[75.80, 26.90], [76.10, 26.95], [76.40, 27.00]]}}
    r = client.post("/v1/infrastructure/assets", json=body, headers=tok("admin_a"))
    assert r.status_code == 201 and r.json()["geometry_kind"] == "line"


def test_list_filters_and_bbox_map(client, solar):
    r = client.get("/v1/infrastructure/assets", params={"category": "solar_farm", "q": "Bhadla"}, headers=tok("viewer_a")).json()
    assert [a["id"] for a in r["items"]] == [solar["id"]]
    m = client.get("/v1/infrastructure/assets/map", params={"west": 70, "south": 25, "east": 78, "north": 29}, headers=tok("viewer_a")).json()
    assert {f["properties"]["category"] for f in m["features"]} >= {"solar_farm", "highway"}
    assert client.get("/v1/infrastructure/assets/map", params={"west": 0, "south": 0, "east": 40, "north": 40}, headers=tok("viewer_a")).status_code == 422


def test_edit_archive_history_export(client, solar):
    aid = solar["id"]
    assert client.patch(f"/v1/infrastructure/assets/{aid}", json={"criticality": 5, "responsible_person": "Site lead (TEST)"}, headers=tok("analyst_a")).status_code == 200
    p = client.put(f"/v1/infrastructure/assets/{aid}/parameters", json=[{"key": "capacity_mw_ac", "value": 40, "unit": "MW", "provenance": "user_provided"}], headers=tok("analyst_a"))
    assert p.status_code == 200
    h = client.get(f"/v1/infrastructure/assets/{aid}/history", headers=tok("viewer_a")).json()
    assert any(e["action"] == "update" and "criticality" in e["changes"] for e in h["audit"])
    assert any(e["table_name"] == "asset_parameters" for e in h["audit"])
    gj = client.get(f"/v1/infrastructure/assets/{aid}/export", params={"format": "geojson"}, headers=tok("viewer_a"))
    assert gj.status_code == 200 and json.loads(gj.text)["geometry"]["type"] == "Polygon"
    csvt = client.get(f"/v1/infrastructure/assets/{aid}/export", params={"format": "csv"}, headers=tok("viewer_a")).text
    assert "capacity_mw_dc" in csvt and "provenance" in csvt.splitlines()[0]
    tmp = client.post("/v1/infrastructure/assets", json={**SOLAR, "name": "To archive", "asset_code": "ARC-1", "thresholds": [], "monitoring": None}, headers=tok("analyst_a")).json()
    assert client.post(f"/v1/infrastructure/assets/{tmp['id']}/archive", headers=tok("analyst_a")).json()["status"] == "archived"
    assert client.post(f"/v1/infrastructure/assets/{tmp['id']}/archive", params={"restore": True}, headers=tok("analyst_a")).json()["status"] == "active"


def test_groups(client, solar):
    g = client.post("/v1/infrastructure/groups", json={"organisation_id": ORG_A, "name": "Rajasthan solar (TEST)"}, headers=tok("analyst_a"))
    assert g.status_code == 201
    gid = g.json()["id"]
    assert client.post(f"/v1/infrastructure/groups/{gid}/members", json=[solar["id"]], headers=tok("analyst_a")).status_code == 200
    lst = client.get("/v1/infrastructure/assets", params={"group_id": gid}, headers=tok("viewer_a")).json()["items"]
    assert [a["id"] for a in lst] == [solar["id"]]


# ============================================================================= import
def test_import_csv_geojson_kml(client):
    csv_bytes = (b"name,category,latitude,longitude,asset_code,criticality\n"
                 b"Tower 1 (TEST),telecom_tower,26.9,75.8,TW-1,3\nNo cat,,26.9,75.8,,\nBad,telecom_tower,95,75,,\nCrit,telecom_tower,26.9,75.8,,9\n")
    r = client.post("/v1/infrastructure/import", data={"organisation_id": ORG_A, "dry_run": "true"},
                    files={"file": ("assets.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=tok("analyst_a")).json()
    assert r["valid"] == 1 and len(r["errors"]) == 3 and not r["created"]
    r = client.post("/v1/infrastructure/import", data={"organisation_id": ORG_A, "dry_run": "false", "default_category": "telecom_tower"},
                    files={"file": ("assets.csv", io.BytesIO(csv_bytes), "text/csv")}, headers=tok("analyst_a")).json()
    assert len(r["created"]) == 2
    kml = b"""<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark><name>Bridge (TEST)</name><LineString><coordinates>75.8,26.9 75.81,26.91</coordinates></LineString></Placemark></kml>"""
    r = client.post("/v1/infrastructure/import", data={"organisation_id": ORG_A, "dry_run": "false", "default_category": "bridge"},
                    files={"file": ("b.kml", io.BytesIO(kml), "application/vnd.google-earth.kml+xml")}, headers=tok("analyst_a")).json()
    assert len(r["created"]) == 1
    # viewer cannot import; org B admin cannot import into org A
    assert client.post("/v1/infrastructure/import", data={"organisation_id": ORG_A}, files={"file": ("a.csv", io.BytesIO(csv_bytes))}, headers=tok("viewer_a")).status_code == 403
    assert client.post("/v1/infrastructure/import", data={"organisation_id": ORG_A}, files={"file": ("a.csv", io.BytesIO(csv_bytes))}, headers=tok("admin_b")).status_code == 403


# ============================================================================= exposure + thresholds + monitoring (Demo F path)
def test_exposure_current_forecast_and_thresholds(client, solar):
    STATE["temp_peak"] = 47.0
    r = client.post(f"/v1/infrastructure/assets/{solar['id']}/exposure", json={"mode": "current_forecast"}, headers=tok("viewer_a"))
    assert r.status_code == 200, r.text
    body = r.json()
    v = body["exposure"]["variables"]["air_temperature_2m"]
    assert v["unit"] == "degC" and v["forecast"]["max"]["value"] == pytest.approx(47.0, abs=0.01)
    assert body["thresholds"]["overall"] == "threshold_exceeded"
    assert body["thresholds"]["results"][0]["lead_time_hours"] > 0
    assert body["vulnerability"]["mode"] == "exposure_only"
    assert body["stored"] and body["explanation"]["headline"].startswith("A configured operational threshold was exceeded")
    assert body["exposure"]["fire_proximity"]["note"].startswith("FIRMS_MAP_KEY")
    assert body["exposure"]["terrain"]["min_m"] == 300.0 and "series" in body["exposure"]
    hist = client.get(f"/v1/infrastructure/assets/{solar['id']}/exposure", headers=tok("viewer_a")).json()["items"]
    assert hist and hist[0]["overall_class"] == "threshold_exceeded"


def test_monitoring_alert_dedup_ack_cooldown(client, solar):
    aid = solar["id"]
    STATE["temp_peak"] = 47.0
    assert client.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("viewer_a")).status_code == 403
    r1 = client.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("analyst_a")).json()
    assert r1["status"] == "completed" and r1["alerts"]["created"] == 1 and r1["exceedance_events"] >= 1
    r2 = client.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("analyst_a")).json()
    assert r2["alerts"] == {"created": 0, "updated": 1, "suppressed": 0}
    alerts = client.get("/v1/infrastructure/alerts", params={"asset_id": aid}, headers=tok("viewer_a")).json()["items"]
    assert len(alerts) == 1 and alerts[0]["occurrences"] == 2 and alerts[0]["classification"] == "threshold_exceeded"
    assert client.post(f"/v1/infrastructure/alerts/{alerts[0]['id']}/acknowledge", headers=tok("analyst_a")).status_code == 404   # no alerts.manage
    ack = client.post(f"/v1/infrastructure/alerts/{alerts[0]['id']}/acknowledge", headers=tok("admin_a"))
    assert ack.status_code == 200 and ack.json()["acknowledged_by"] == U["admin_a"]
    r3 = client.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("analyst_a")).json()
    assert r3["alerts"]["suppressed"] == 1 and r3["alerts"]["created"] == 0
    recs = client.get(f"/v1/infrastructure/assets/{aid}/exposure", headers=tok("viewer_a")).json()["items"]
    mon_rec = next(r for r in recs if r["mode"] == "monitoring")
    full = client.get(f"/v1/infrastructure/exposure/{mon_rec['id']}", headers=tok("viewer_a")).text
    user_rec = next(r for r in recs if r["mode"] == "current_forecast")
    full_user = client.get(f"/v1/infrastructure/exposure/{user_rec['id']}", headers=tok("viewer_a")).text
    SIZES.update(monitoring_record_bytes=len(full), user_record_bytes=len(full_user))
    assert len(full) < 60_000 and '"series"' not in full          # bounded storage for repeated monitoring
    hist = client.get(f"/v1/infrastructure/assets/{aid}/history", headers=tok("viewer_a")).json()["monitoring_executions"]
    assert len(hist) == 3 and all(e["status"] == "completed" for e in hist)
    ov = client.get("/v1/infrastructure/monitoring", headers=tok("viewer_a")).json()
    assert ov["scheduler"]["configured"] and ov["configurations"][0]["last_success_at"]


def test_scheduled_run_due_requires_secret(client):
    assert client.post("/v1/infrastructure/monitoring/run-due").status_code == 401
    assert client.post("/v1/infrastructure/monitoring/run-due", headers={"X-Aether-Cron-Secret": "wrong"}).status_code == 401
    r = client.post("/v1/infrastructure/monitoring/run-due", headers={"X-Aether-Cron-Secret": "cron-secret-for-tests"})
    assert r.status_code == 200 and "does not run a background scheduler" in r.json()["note"]


def test_insufficient_information_asset(client):  # Demo H path
    body = {"organisation_id": ORG_A, "name": "Unspecified substation (TEST)", "category": "electrical_substation",
            "geometry": {"type": "Point", "coordinates": [75.78, 26.92]}}
    a = client.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a")).json()
    assert any("no operational thresholds" in s for s in a["registration_report"]["analyses_unavailable"])
    e = client.post(f"/v1/infrastructure/assets/{a['id']}/exposure", json={}, headers=tok("analyst_a")).json()
    assert e["thresholds"]["overall"] == "insufficient_information" and e["vulnerability"]["mode"] == "exposure_only"
    assert e["explanation"]["headline"].startswith("Exposure assessment only")
    assert "voltage_kv" in e["explanation"]["sections"]["parameters_missing"]
    assert "probability" not in json.dumps(e["vulnerability"]["results"])


# ============================================================================= spacecraft (Demo D/E paths)
def test_spacecraft_lookup_register_and_orbital_exposure(client):
    lk = client.get("/v1/infrastructure/spacecraft/lookup/25544", headers=tok("viewer_a")).json()
    assert lk["orbit"]["classification"]["class"] == "LEO" and "never inferred" in lk["note"]
    assert client.get("/v1/infrastructure/spacecraft/lookup/99999999", headers=tok("viewer_a")).status_code == 404
    body = {"organisation_id": ORG_A, "name": "ISS (TEST REGISTRATION)", "category": "space_station", "spacecraft": {"norad_id": 25544, "operator_name": "ISS partners"}}
    a = client.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert a.status_code == 201, a.text
    aid = a.json()["id"]
    assert any("Drag force" in s for s in a.json()["registration_report"]["analyses_unavailable"])
    e = client.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"mode": "orbital", "start": "2026-12-01T12:00:00Z", "hours": 6, "step_s": 600,
                                                                        "drivers": {"f107": 150, "f107a": 150, "ap": 15}}, headers=tok("analyst_a")).json()
    assert e["exposure"]["drag"]["status"] == "insufficient_information" and e["exposure"]["thermosphere"]["min"] > 0
    assert "not observed tracking" in e["exposure"]["propagation"]["nature"]
    client.put(f"/v1/infrastructure/assets/{aid}/parameters", json=[
        {"key": "mass_kg", "value": 420000, "unit": "kg", "provenance": "engineering_assumption", "source_reference": "Hypothetical reference value for demonstration"},
        {"key": "cross_section_m2", "value": 1600, "unit": "m²", "provenance": "engineering_assumption", "source_reference": "Hypothetical"},
        {"key": "drag_coefficient", "value": 2.2, "provenance": "engineering_assumption", "source_reference": "Free-molecular flow assumption"}], headers=tok("analyst_a"))
    e2 = client.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"mode": "orbital", "start": "2026-12-01T12:00:00Z", "hours": 6, "step_s": 600,
                                                                         "drivers": {"f107": 150, "f107a": 150, "ap": 15}}, headers=tok("analyst_a")).json()
    assert e2["exposure"]["drag"]["status"] == "preliminary" and e2["exposure"]["drag"]["result"]["force_N"] > 0


def _cks(line: str) -> str:
    return line[:68] + str(sum(int(c) if c.isdigit() else (1 if c == "-" else 0) for c in line[:68]) % 10)


def test_manual_tle_spacecraft(client):
    base = ["1 25544U 98067A   08264.51782528 -.00002182  00000-0 -11606-4 0  2927",
            "2 25544  51.6416 247.4627 0006703 130.5360 325.0288 15.72125391563537"]
    body = {"organisation_id": ORG_A, "name": "Manual TLE duplicate (TEST)", "category": "leo_satellite", "spacecraft": {"tle": base}}
    dup = client.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert dup.status_code == 409 and dup.json()["detail"]["code"] == "duplicate"     # NORAD 25544 already registered in org A
    tle = [_cks(base[0].replace("25544U", "90001U")), _cks(base[1].replace("2 25544 ", "2 90001 "))]   # SYNTHETIC catalogue number
    r = client.post("/v1/infrastructure/assets", json={**body, "name": "Manual TLE spacecraft (TEST)", "spacecraft": {"tle": tle}}, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    bad = {**body, "name": "Bad TLE", "spacecraft": {"tle": [tle[0][:-1] + str((int(tle[0][-1]) + 1) % 10), tle[1]]}}
    assert client.post("/v1/infrastructure/assets", json=bad, headers=tok("analyst_a")).json()["detail"]["code"] == "invalid_elements"


# ============================================================================= compare
def test_compare(client, solar):
    other = client.post("/v1/infrastructure/assets", json={**SOLAR, "name": "Second farm (TEST)", "asset_code": "SOL-2", "monitoring": None}, headers=tok("analyst_a")).json()
    r = client.post("/v1/infrastructure/compare", json={"asset_ids": [solar["id"], other["id"]]}, headers=tok("viewer_a")).json()
    assert r["domain"] == "terrestrial" and other["id"] in r["missing_assessment"] and "No safety ranking" in r["note"]
    sc = client.get("/v1/infrastructure/assets", params={"domain": "orbital"}, headers=tok("viewer_a")).json()["items"][0]
    assert client.post("/v1/infrastructure/compare", json={"asset_ids": [solar["id"], sc["id"]]}, headers=tok("viewer_a")).status_code == 422


# ============================================================================= organisation isolation (Demo G)
def test_cross_organisation_isolation(client, solar):
    aid = solar["id"]
    b = tok("admin_b")
    assert client.get(f"/v1/infrastructure/assets/{aid}", headers=b).status_code == 404
    assert client.patch(f"/v1/infrastructure/assets/{aid}", json={"name": "x"}, headers=b).status_code == 404
    assert client.post(f"/v1/infrastructure/assets/{aid}/exposure", json={}, headers=b).status_code == 404
    assert client.get(f"/v1/infrastructure/assets/{aid}/export", headers=b).status_code == 404
    assert client.get(f"/v1/infrastructure/assets/{aid}/history", headers=b).status_code == 404
    assert client.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=b).status_code == 404
    assert client.post(f"/v1/infrastructure/assets/{aid}/archive", headers=b).status_code == 404
    assert client.put(f"/v1/infrastructure/assets/{aid}/parameters", json=[], headers=b).status_code == 404
    assert client.get("/v1/infrastructure/assets", headers=b).json()["items"] == []
    assert client.get("/v1/infrastructure/alerts", params={"open_only": False}, headers=b).json()["items"] == []
    assert client.get("/v1/infrastructure/assets/map", params={"west": 70, "south": 25, "east": 78, "north": 29}, headers=b).json()["features"] == []
    assert client.post("/v1/infrastructure/compare", json={"asset_ids": [aid, aid]}, headers=b).status_code == 404
    assert client.post("/v1/infrastructure/assets", json={**SOLAR, "name": "into A"}, headers=b).status_code == 403
    a_alert = client.get("/v1/infrastructure/alerts", params={"open_only": False}, headers=tok("viewer_a")).json()["items"]
    if a_alert:
        assert client.post(f"/v1/infrastructure/alerts/{a_alert[0]['id']}/acknowledge", headers=b).status_code == 404
    th = client.get(f"/v1/infrastructure/assets/{aid}", headers=tok("viewer_a")).json()["thresholds"][0]["id"]
    assert client.delete(f"/v1/infrastructure/thresholds/{th}", headers=b).status_code == 404
    # super admin sees everything
    assert client.get(f"/v1/infrastructure/assets/{aid}", headers=tok("super")).status_code == 200


def test_unauthenticated_rejected(client):
    assert client.get("/v1/infrastructure/assets").status_code == 401
    assert client.get("/v1/infrastructure/categories").status_code == 401


def test_report_record_sizes():
    """Not an assertion of science: records measured sizes for PHASE_3_RESOURCE_CONSUMPTION.md."""
    print("\nRECORD SIZES", SIZES)
    assert SIZES.get("monitoring_record_bytes", 0) > 0
