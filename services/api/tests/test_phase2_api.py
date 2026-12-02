"""Phase 2 API tests. Science providers are served from labelled fixtures (engines/tests/fixtures)."""
import time

import httpx
import pytest

from .conftest import ORG_A, ORG_B, auth


def wait_job(client, job_id, who="admin_a", timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = client.get(f"/v1/analyses/{job_id}", headers=auth(who))
        if r.status_code == 200 and r.json()["job"]["status"] in ("completed", "failed"):
            return r.json()
        time.sleep(0.1)
    raise AssertionError("job did not finish")


# ---------------------------------------------------------------- space weather
@pytest.mark.parametrize("path,var", [("/v1/space-weather/solar-wind?hours=168", "solar_wind_speed"), ("/v1/space-weather/imf?hours=168", "imf_bz_gsm"),
                                      ("/v1/space-weather/xray", "xray_flux_long"), ("/v1/space-weather/protons", "proton_flux_ge10mev")])
def test_space_weather_series(client, path, var):
    r = client.get(path, headers=auth())
    assert r.status_code == 200, r.text
    b = r.json()
    assert "direct_observation" in b["observation_kinds"]
    assert b["provenance"]["url"].startswith("https://services.swpc.noaa.gov/")
    assert var in b["data"]["series"]


def test_old_l1_data_flagged_stale(client):
    b = client.get("/v1/space-weather/solar-wind?hours=168", headers=auth()).json()
    assert b["status"] in ("stale", "unavailable")  # fixture timestamps are days old → must not be shown as current


def test_scales_flares_alerts(client):
    s = client.get("/v1/space-weather/scales", headers=auth()).json()
    assert s["current"]["G"] == 0 and set(s["definitions"]) == {"R", "S", "G"}
    assert client.get("/v1/space-weather/flares", headers=auth()).json()["events"][0]["max_class"] == "B3.1"
    assert client.get("/v1/space-weather/alerts", headers=auth()).json()["alerts"][0]["product_id"] == "A20F"


def test_historical_kp_and_dst(client):
    k = client.get("/v1/space-weather/history/kp?start=2024-05-10T00:00:00Z&end=2024-05-12T21:00:00Z", headers=auth()).json()
    assert max(p[1] for p in k["data"]["series"]["kp_index"]["points"]) == 9.0
    assert k["data"]["series"]["kp_index"]["index_status"] == ["definitive"]
    d = client.get("/v1/space-weather/dst?year=2024&month=5", headers=auth()).json()
    assert min(p[1] for p in d["data"]["series"]["dst_index"]["points"] if p[1] is not None) == -406
    assert d["data"]["series"]["dst_index"]["index_status"] == ["provisional"]


def test_sw001_assessment_lists_inputs(client):
    r = client.get("/v1/space-weather/assessment", headers=auth()).json()
    assert r["engine"] == "AETHER-SW-001" and "official_alerts" in r and r["input_errors"] == {}


# ---------------------------------------------------------------- solar
def test_solar_image_and_meta(client):
    r = client.get("/v1/solar/latest/0171.jpg?size=512", headers=auth())
    assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg" and r.headers["x-image-file-time"].startswith("2026-12-02T09:00")
    m = client.get("/v1/solar/latest/0304/meta", headers=auth()).json()
    assert "chromosphere" in m["physical_significance"].lower() and m["provenance"]["source_id"] == "nasa-sdo"
    assert client.get("/v1/solar/latest/9999.jpg", headers=auth()).status_code == 422


# ---------------------------------------------------------------- atmosphere
def test_atmosphere_open_meteo(client):
    r = client.get("/v1/atmosphere/point?latitude=23.18&longitude=79.99&variables=air_temperature_2m,wind_speed_10m,cape&model=gfs", headers=auth())
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["missing_variables"] == ["cape"]
    assert b["data"]["series"]["wind_speed_10m"]["unit"] == "m/s"
    assert set(b["observation_kinds"]) <= {"model_output", "forecast"}       # never 'direct_observation'
    assert any("non-commercial" in x for x in b["limitations"])


def test_atmosphere_nasa_power(client):
    r = client.get("/v1/atmosphere/point?latitude=28.6&longitude=77.2&provider=nasa-power&variables=air_temperature_2m_max,surface_pressure"
                   "&start=2024-05-25&end=2024-05-27", headers=auth())
    b = r.json()
    assert b["data"]["series"]["surface_pressure"]["unit"] == "hPa"
    assert b["data"]["series"]["air_temperature_2m_max"]["points"][2][1] is None   # fill value → null


@pytest.mark.parametrize("q", ["variables=not_a_var", "variables=" + ",".join(["air_temperature_2m"] * 13), "forecast_days=30", "latitude=95"])
def test_atmosphere_validation(client, q):
    base = {"latitude": "23", "longitude": "80"}
    url = "/v1/atmosphere/point?" + "&".join(f"{k}={v}" for k, v in base.items() if not q.startswith(k)) + "&" + q
    assert client.get(url, headers=auth()).status_code == 422


def test_grid_bounds_enforced(client):
    assert client.get("/v1/atmosphere/grid?west=-180&south=-90&east=180&north=90", headers=auth()).status_code == 422
    assert client.get("/v1/atmosphere/grid?west=10&south=10&east=5&north=20", headers=auth()).status_code == 422


# ---------------------------------------------------------------- EO & credentials
def test_fires_without_key_is_honest(client):
    r = client.get("/v1/eo/fires?west=80&south=21&east=82&north=23", headers=auth())
    assert r.status_code == 503
    d = r.json()["detail"]
    assert d["code"] == "credentials_missing" and d["missing"] == ["FIRMS_MAP_KEY"] and "No data is shown" in d["message"]


def test_s2_search(client):
    r = client.get("/v1/eo/sentinel2/search?west=79.9&south=23&east=80.1&north=23.2&start=2025-12-01&end=2025-12-31", headers=auth())
    assert r.status_code == 200 and r.json()["items"][0]["assets"]["red"]["offset"] == -0.1


# ---------------------------------------------------------------- orbital
def test_catalogue_and_object(client):
    r = client.get("/v1/orbital/catalogue/search?q=25544", headers=auth()).json()
    assert r["results"][0]["regime"] == "LEO" and "TEME" in r["results"][0]["frame_note"]
    o = client.get("/v1/orbital/objects/25544?minutes=30", headers=auth()).json()
    assert o["data_class"] == "derived" and len(o["track"]) == 31 and o["object"]["period_min"] > 90


# ---------------------------------------------------------------- sources
def test_sources_never_claim_operational_without_retrieval(client):
    s = {x["source_id"]: x for x in client.get("/v1/sources", headers=auth()).json()["sources"]}
    assert s["nasa-power"]["status"] == "unverified"
    assert s["nasa-firms"]["status"] == "credentials_missing"
    client.get("/v1/space-weather/protons", headers=auth())
    s = {x["source_id"]: x for x in client.get("/v1/sources", headers=auth()).json()["sources"]}
    assert s["noaa-swpc"]["status"] == "operational" and s["noaa-swpc"]["last_successful_retrieval"]


def test_upstream_failure_marks_source_failing(client):
    from app import ingest
    ingest.reset(httpx.MockTransport(lambda r: httpx.Response(503)))
    r = client.get("/v1/space-weather/protons", headers=auth())
    assert r.status_code == 503 and r.json()["detail"]["status"] == "unavailable"
    s = {x["source_id"]: x for x in client.get("/v1/sources", headers=auth()).json()["sources"]}
    assert s["noaa-swpc"]["status"] == "failing" and s["noaa-swpc"]["recent_failures"]


def test_manual_refresh_super_admin_only_with_cooldown(client):
    assert client.post("/v1/sources/noaa-swpc/refresh", headers=auth("admin_a")).status_code == 403
    r = client.post("/v1/sources/noaa-swpc/refresh", headers=auth("super"))
    assert r.status_code == 200 and r.json()["ok"]
    assert client.post("/v1/sources/noaa-swpc/refresh", headers=auth("super")).status_code == 429
    assert client.post("/v1/sources/nasa-firms/refresh", headers=auth("super")).status_code == 503


# ---------------------------------------------------------------- analyses
def test_space_weather_history_job_end_to_end(client):
    body = {"organisation_id": ORG_A, "title": "May 2024 storm", "request": {"type": "space_weather_history",
            "start": "2024-05-10T00:00:00Z", "end": "2024-05-12T21:00:00Z"}}
    r = client.post("/v1/analyses", headers=auth("admin_a"), json=body)
    assert r.status_code == 202, r.text
    jid = r.json()["job"]["id"]
    res = wait_job(client, jid)
    assert res["job"]["status"] == "completed", res["job"].get("error")
    out = res["results"][0]["result"]
    assert out["detections"][0]["level"] == "G5" and out["dst_summary"]["min_dst_nT"] == -406
    csv = client.get(f"/v1/analyses/{jid}/download?format=csv", headers=auth("admin_a"))
    assert csv.status_code == 200 and "geomagnetic_storm" in csv.text
    # privacy: another organisation cannot see it
    assert client.get(f"/v1/analyses/{jid}", headers=auth("admin_b")).status_code == 404
    assert client.get(f"/v1/analyses/{jid}/download", headers=auth("admin_b")).status_code == 404
    # save & retrieve
    assert client.patch(f"/v1/analyses/{jid}", headers=auth("admin_a"), json={"saved": True}).json()["saved"] is True
    assert client.patch(f"/v1/analyses/{jid}", headers=auth("viewer_a"), json={"saved": False}).status_code == 403
    items = client.get("/v1/analyses?saved=true", headers=auth("viewer_a")).json()["items"]
    assert [i["id"] for i in items] == [jid]


def test_atmospheric_job_abstains_with_short_reference(client):
    body = {"organisation_id": ORG_A, "request": {"type": "atmospheric_point", "latitude": 28.6, "longitude": 77.2, "start": "2024-05-25",
                                                  "end": "2024-05-27", "variables": ["air_temperature_2m_max"]}}
    jid = client.post("/v1/analyses", headers=auth("admin_a"), json=body).json()["job"]["id"]
    out = wait_job(client, jid)["results"][0]["result"]
    assert out["detections"] == [] and out["abstentions"][0]["status"] == "insufficient_reference"   # fixture has 1 reference year


@pytest.mark.parametrize("req", [
    {"type": "atmospheric_point", "latitude": 28.6, "longitude": 77.2, "start": "2020-01-01", "end": "2022-01-01", "variables": ["precipitation"]},
    {"type": "atmospheric_point", "latitude": 28.6, "longitude": 77.2, "start": "2024-01-01", "end": "2024-01-02", "variables": ["bogus"]},
    {"type": "space_weather_history", "start": "2024-01-01T00:00:00Z", "end": "2024-03-01T00:00:00Z"},
    {"type": "sentinel2_indices", "bbox": [77, 28, 78, 29], "start": "2025-01-01", "end": "2025-01-31"},
])
def test_unbounded_requests_rejected(client, req):
    assert client.post("/v1/analyses", headers=auth("admin_a"), json={"organisation_id": ORG_A, "request": req}).status_code == 422


def test_viewer_and_cross_org_cannot_submit(client):
    req = {"type": "space_weather_history", "start": "2024-05-10T00:00:00Z", "end": "2024-05-11T00:00:00Z"}
    assert client.post("/v1/analyses", headers=auth("viewer_a"), json={"organisation_id": ORG_A, "request": req}).status_code == 403
    assert client.post("/v1/analyses", headers=auth("admin_a"), json={"organisation_id": ORG_B, "request": req}).status_code == 403


def test_analyses_require_service_key(env, client):
    from app import config
    env.delenv("SUPABASE_SERVICE_ROLE_KEY")
    config.get_settings.cache_clear()
    req = {"type": "space_weather_history", "start": "2024-05-10T00:00:00Z", "end": "2024-05-11T00:00:00Z"}
    r = client.post("/v1/analyses", headers=auth("admin_a"), json={"organisation_id": ORG_A, "request": req})
    assert r.status_code == 503 and "SUPABASE_SERVICE_ROLE_KEY" in r.json()["detail"]["message"]


def test_rate_limit(env):
    from app import config
    from app.main import create_app
    from fastapi.testclient import TestClient
    env.setenv("RATE_LIMIT_PER_MINUTE", "3")
    config.get_settings.cache_clear()
    c = TestClient(create_app())
    codes = [c.get("/v1/system/modules").status_code for _ in range(5)]
    assert codes[:3] == [401, 401, 401] and codes[3] == 429
    config.get_settings.cache_clear()


def test_cache_cleanup_enforces_size(env, tmp_path):
    from app import config, jobs
    env.setenv("RASTER_CACHE_DIR", str(tmp_path))
    env.setenv("RASTER_CACHE_MAX_MB", "1")
    config.get_settings.cache_clear()
    for i in range(3):
        d = tmp_path / f"job{i}"
        d.mkdir()
        (d / "x.tif").write_bytes(b"0" * 700_000)
        time.sleep(0.01)
    res = jobs.cleanup_cache()
    assert res["bytes"] <= 1024 * 1024 and not (tmp_path / "job0").exists()
    config.get_settings.cache_clear()


def test_geocode(client):
    from app import ingest
    ingest.reset(httpx.MockTransport(lambda r: httpx.Response(200, json={"results": [{"name": "Jabalpur", "admin1": "Madhya Pradesh", "country": "India",
                                                                                        "latitude": 23.16697, "longitude": 79.95006, "elevation": 412.0}]})))
    r = client.get("/v1/geocode?q=Jabalpur", headers=auth()).json()
    assert r["results"][0]["country"] == "India" and "GeoNames" in r["provenance"]["provider"]


def test_startup_recovery_marks_interrupted_inprocess_jobs_failed(client, fake_supabase):
    import asyncio

    from app import jobs
    t = fake_supabase.tables["analysis_jobs"]
    t.extend([
        {"id": "j1", "organisation_id": "x", "job_type": "atmospheric_point", "status": "processing"},
        {"id": "j2", "organisation_id": "x", "job_type": "sentinel2_indices", "status": "queued"},
        {"id": "j3", "organisation_id": "x", "job_type": "atmospheric_point", "status": "completed"},
        {"id": "j4", "organisation_id": "x", "job_type": "orbital_batch", "status": "queued"},   # worker-owned type
    ])
    asyncio.run(jobs.recover_interrupted())
    st = {r["id"]: r["status"] for r in t if r["id"].startswith("j")}
    assert st == {"j1": "failed", "j2": "failed", "j3": "completed", "j4": "queued"}
    assert all("Interrupted" in r["error"] for r in t if r["id"] in ("j1", "j2"))
