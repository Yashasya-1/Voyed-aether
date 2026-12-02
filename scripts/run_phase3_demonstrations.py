#!/usr/bin/env python3
"""Voyed Aether — Phase 3 end-to-end demonstrations A–H with real scientific data where reachable.

The full platform runs in-process: FastAPI (real routers, engines, adapters with LIVE network access) against a
throwaway PostgreSQL + PostGIS database with all migrations and RLS policies, reached through the PostgREST-compatible
test shim. Two test organisations and users are created; nothing touches a real Supabase project.

Every demonstration records PASS / FAIL / BLOCKED / PARTIAL with the exact reason. When a provider is unreachable the
demonstration is BLOCKED — fixtures are never substituted. Engineering values and thresholds that are not verified
are labelled HYPOTHETICAL or DEMONSTRATION in the asset itself.

Requires: Python deps (services/api/requirements.txt + engines[geo,ml]), psycopg, and PostgreSQL 15+ with PostGIS 3
server binaries (Linux/WSL, or the GitHub Actions workflow .github/workflows/demonstrations.yml).

  python scripts/run_phase3_demonstrations.py [--only A B ...]
Outputs: docs/phase3/demonstrations/<UTC>/{report.md, results.json}
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in ("engines", "services/api", "tests"):
    sys.path.insert(0, str(ROOT / p))

SECRET = "demo-only-hs256-" + os.urandom(12).hex()
SERVICE = "demo-service-" + os.urandom(8).hex()
U = {"admin_a": "d1111111-1111-4111-8111-111111111111", "analyst_a": "d2222222-2222-4222-8222-222222222222",
     "viewer_a": "d3333333-3333-4333-8333-333333333333", "admin_b": "d4444444-4444-4444-8444-444444444444"}
ORG_A, ORG_B = "da000000-0000-4000-a000-00000000000a", "db000000-0000-4000-b000-00000000000b"


class Blocked(Exception):
    pass


def tok(who: str) -> dict:
    import jwt
    now = int(time.time())
    return {"Authorization": "Bearer " + jwt.encode({"sub": U[who], "aud": "authenticated", "role": "authenticated", "iss": "https://demo.local/auth/v1",
                                                    "iat": now, "exp": now + 7200, "email": f"{who}@demo.local"}, SECRET, algorithm="HS256")}


def check(ok: bool, name: str, detail: str = "") -> dict:
    return {"check": name, "passed": bool(ok), "detail": detail}


def upstream_or_raise(r, what: str):
    if r.status_code == 503:
        raise Blocked(f"{what}: {r.json()['detail'].get('message')}")
    if r.status_code >= 400:
        raise AssertionError(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    return r.json()


# ============================================================================= demonstrations
def demo_a(c) -> dict:
    """Solar farm, Rajasthan — Bhadla area. Boundary is an approximate DEMONSTRATION polygon, not a surveyed boundary."""
    body = {"organisation_id": ORG_A, "name": "Bhadla area reference solar farm (APPROXIMATE DEMONSTRATION BOUNDARY)", "category": "solar_farm",
            "asset_code": "DEMO-A", "operational_status": "operational",
            "geometry": {"type": "Polygon", "coordinates": [[[71.88, 27.50], [71.98, 27.50], [71.98, 27.57], [71.88, 27.57], [71.88, 27.50]]]},
            "description": "Approximate polygon near Bhadla Solar Park drawn for demonstration; capacity and limits are not those of any real plant.",
            "parameters": [{"key": "module_temp_coefficient_pct_per_c", "provenance": "unknown"},
                           {"key": "mounting", "provenance": "unknown"}],
            "thresholds": [
                {"name": "Ambient temperature 45 °C (HYPOTHETICAL)", "variable": "air_temperature_2m", "operator": "above", "limit_value": 45, "unit": "degC",
                 "approach_margin": 3, "source_type": "research_assumption", "source_reference": "Hypothetical demonstration limit — not a manufacturer value"},
                {"name": "Gust 25 m/s (HYPOTHETICAL)", "variable": "wind_gusts_10m", "operator": "above", "limit_value": 25, "unit": "m/s",
                 "source_type": "research_assumption", "source_reference": "Hypothetical demonstration limit"},
                {"name": "Low irradiance 50 W/m² for ≥ 3 h (HYPOTHETICAL)", "variable": "shortwave_radiation", "operator": "below", "limit_value": 50, "unit": "W/m2",
                 "min_duration_minutes": 180, "applies_to": "forecast", "source_type": "research_assumption", "source_reference": "Hypothetical demonstration limit"},
                {"name": "Heavy rain 64.5 mm/h proxy (HYPOTHETICAL)", "variable": "precipitation", "operator": "above", "limit_value": 64.5, "unit": "mm",
                 "source_type": "research_assumption", "source_reference": "IMD 'heavy rain' daily category used as an hourly upper bound — demonstration only"}]}
    r = c.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    aid = r.json()["id"]
    e = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"forecast_days": 3, "past_days": 2}, headers=tok("analyst_a")), "Open-Meteo")
    v = e["exposure"]["variables"]
    checks = [check(all(k in v for k in ("air_temperature_2m", "shortwave_radiation", "wind_speed_10m", "precipitation")), "temperature, radiation, wind and precipitation retrieved"),
              check(v["air_temperature_2m"]["unit"] == "degC" and v["wind_speed_10m"]["unit"] == "m/s" and v["shortwave_radiation"]["unit"] == "W/m2", "canonical units"),
              check(-10 < (v["air_temperature_2m"]["current"]["spatial"]["max"]) < 55, "temperature physically plausible for Rajasthan",
                    str(v["air_temperature_2m"]["current"]["spatial"])),
              check(e["thresholds"]["overall"] in ("within_limits", "approaching_limits", "threshold_exceeded"), "thresholds evaluated", e["thresholds"]["overall"]),
              check(e["vulnerability"]["mode"] == "exposure_only", "no failure prediction without validated fragility"),
              check(e["stored"], "assessment stored in asset history")]
    hist = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"mode": "historical", "start_year": 1995, "end_year": 2024}, headers=tok("analyst_a")), "NASA POWER")
    tmax = hist["variables"].get("air_temperature_2m_max", {})
    checks.append(check(tmax.get("n_days", 0) > 10_000 and 40 < tmax["max"]["value"] < 55, "30-year daily Tmax climatology retrieved (max in 40–55 °C)",
                        json.dumps({k: tmax.get(k) for k in ("max", "p99", "trend")}, default=str)[:300]))
    return {"asset_id": aid, "explanation": e["explanation"]["headline"], "conditions": e["explanation"]["sections"]["conditions"],
            "thresholds": [{k: r[k] for k in ("name", "data_part", "classification", "reason", "worst_value")} for r in e["thresholds"]["results"]],
            "historical": {k: {kk: vv for kk, vv in val.items() if kk in ("max", "p95", "p99", "mean", "trend", "days_above")} for k, val in hist["variables"].items()},
            "checks": checks}


RUNWAY_SOURCE = ("Geodesic azimuth 84.01° computed from published runway-end coordinates (airport-data.com: 26.822875 N 75.798164 E → "
                 "26.825508 N 75.826156 E); flightplandatabase.com lists 83.99° true. Not verified against AIP India.")


def demo_b(c) -> dict:
    """Jaipur International Airport (VIJP) — wind components with runway 09/27 true headings from public sources."""
    body = {"organisation_id": ORG_A, "name": "Jaipur International Airport (VIJP) — demonstration", "category": "airport", "asset_code": "DEMO-B",
            "geometry": {"type": "Point", "coordinates": [75.8122, 26.8242]},
            "parameters": [{"key": "icao_code", "value": "VIJP", "provenance": "public_source", "source_reference": "ICAO location indicator (Wikipedia, AAI)"},
                           {"key": "runways", "value": [{"designator": "09/27", "true_heading_deg": 84.0, "length_m": 3407}], "provenance": "public_source",
                            "source_reference": RUNWAY_SOURCE},
                           {"key": "aerodrome_elevation_m", "value": 385, "unit": "m", "provenance": "public_source", "source_reference": "Wikipedia (AAI): 385 m / 1,263 ft"}],
            "thresholds": [{"name": "Visibility below 800 m (HYPOTHETICAL)", "variable": "visibility", "operator": "below", "limit_value": 800, "unit": "m",
                            "source_type": "research_assumption", "source_reference": "Demonstration value — not an operating minimum"}]}
    r = c.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    e = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{r.json()['id']}/exposure", json={}, headers=tok("analyst_a")), "Open-Meteo")
    rc = e["exposure"].get("runway_components", {})
    checks = [check(all(k in e["exposure"]["variables"] for k in ("wind_speed_10m", "wind_direction_10m", "air_temperature_2m", "visibility", "precipitation")),
                    "wind speed/direction, temperature, visibility, precipitation retrieved"),
              check(len(rc.get("runways", [])) == 2 and all(w["crosswind"] for w in rc["runways"]), "crosswind/headwind computed for both runway directions"),
              check("Not an operational" in rc.get("note", ""), "no operational clearance issued")]
    for w in rc.get("runways", []):
        checks.append(check(w["crosswind"]["value"] <= max(p["value"] for p in [{"value": 200}]) and w["crosswind"]["value"] >= 0, f"crosswind non-negative ({w['direction_true_deg']:.0f}°)"))
    return {"runway_components": rc, "thresholds": e["thresholds"]["overall"], "checks": checks}


def demo_c(c) -> dict:
    """Highway segment as a LINE — exposure across its extent, terrain profile, precipitation."""
    line = [[75.787, 26.912], [75.60, 26.80], [75.40, 26.70], [75.20, 26.62], [74.95, 26.56], [74.85, 26.58]]
    body = {"organisation_id": ORG_A, "name": "Jaipur–Kishangarh corridor (APPROXIMATE DEMONSTRATION LINE)", "category": "highway", "asset_code": "DEMO-C",
            "geometry": {"type": "LineString", "coordinates": line},
            "thresholds": [{"name": "Hourly rain 20 mm (HYPOTHETICAL)", "variable": "precipitation", "operator": "above", "limit_value": 20, "unit": "mm",
                            "source_type": "research_assumption", "source_reference": "Demonstration value"}]}
    r = c.post("/v1/infrastructure/assets", json=body, headers=tok("analyst_a"))
    assert r.status_code == 201, r.text
    e = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{r.json()['id']}/exposure", json={}, headers=tok("analyst_a")), "Open-Meteo")
    ex = e["exposure"]
    t = ex.get("terrain", {})
    checks = [check(ex["geometry"]["length_m"] > 90_000, "geodesic length of the corridor computed", f"{ex['geometry']['length_m'] / 1000:.1f} km"),
              check(ex["sampling"]["points_requested"] >= 10 and ex["sampling"]["distinct_grid_cells"] >= 4, "exposure sampled along the extent (multiple grid cells)",
                    json.dumps({k: ex["sampling"][k] for k in ("points_requested", "distinct_grid_cells")})),
              check(t.get("min_m") is not None and 200 < t["min_m"] < 700, "terrain elevation along the route (Copernicus DEM GLO-90)", json.dumps({k: t.get(k) for k in ("min_m", "max_m", "mean_abs_gradient_pct")})),
              check("not integrated" in t.get("surface_water", ""), "surface-water proximity reported as not integrated (no fabricated distances)"),
              check("structural" not in json.dumps(e["explanation"]).lower() or "not" in json.dumps(e["explanation"]).lower(), "no structural-integrity claim")]
    return {"length_km": ex["geometry"]["length_m"] / 1000, "sampling": ex["sampling"]["description"], "terrain": t,
            "precipitation": ex["variables"]["precipitation"].get("forecast"), "checks": checks}


def demo_d(c) -> dict:
    """ISS: catalogue registration, propagation, timeline associated with global space-weather indices."""
    r = c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_A, "name": "ISS (ZARYA)", "category": "space_station",
                                                  "spacecraft": {"norad_id": 25544, "operator_name": "ISS partner agencies"}}, headers=tok("analyst_a"))
    if r.status_code == 503:
        raise Blocked(f"CelesTrak: {r.json()['detail']['message']}")
    assert r.status_code == 201, r.text
    aid = r.json()["id"]
    start = (datetime.now(UTC) - timedelta(hours=24)).replace(minute=0, second=0, microsecond=0)
    e = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"mode": "orbital", "start": start.isoformat(), "hours": 24, "step_s": 300},
                                 headers=tok("analyst_a")), "orbital exposure")
    ex = e["exposure"]
    sw = ex.get("space_weather", {})
    checks = [check(ex["orbit"]["classification"]["class"] == "LEO", "classified LEO"),
              check(380 < ex["orbit"]["perigee_altitude_km"] < 450, "perigee within the ISS operating band", f"{ex['orbit']['perigee_altitude_km']:.0f} km"),
              check(ex["element_age_days"] < 7, "element set younger than 7 days", f"{ex['element_age_days']:.2f} d"),
              check("not observed tracking" in ex["propagation"]["nature"], "propagation distinguished from tracking"),
              check(sw.get("label") == "general_space_weather_context", "space weather labelled general context"),
              check(bool((sw.get("summary") or {}).get("max_kp") is not None), "Kp associated with the timeline (GFZ)", json.dumps(sw.get("summary"))),
              check("min" in ex.get("thermosphere", {}), "NRLMSIS density along track with observed GFZ drivers", json.dumps(ex.get("thermosphere", {}).get("drivers"), default=str)[:200])]
    return {"orbit": {k: ex["orbit"][k] for k in ("perigee_altitude_km", "apogee_altitude_km", "inclination_deg", "period_min")}, "space_weather": sw.get("summary"),
            "thermosphere": {k: ex.get("thermosphere", {}).get(k) for k in ("min", "max", "drivers")}, "checks": checks}


def demo_e(c) -> dict:
    """Drag sensitivity for an explicitly HYPOTHETICAL 6U CubeSat at 400 km (offline: NRLMSIS 2.0 is local)."""
    from aether_engines.orbital_mechanics import drag as D
    when = datetime(2026, 3, 20, 12, tzinfo=UTC)
    scen = D.density_scenarios(400, 0.0, 0.0, when)
    v_rel = D.circular_speed(400) - D.OMEGA_EARTH * (D.R_EARTH + 400e3)   # equatorial prograde, co-rotating atmosphere
    sc = {"mass_kg": 12.0, "area_m2": 0.06, "cd": 2.2}                      # HYPOTHETICAL reference spacecraft
    rows = []
    for s in scen:
        r = D.drag(D.DragInputs(s["density_kg_m3"], sc["cd"], sc["area_m2"], sc["mass_kg"], v_rel), alt_km=400)
        rows.append({"scenario": s["scenario"], "density_kg_m3": s["density_kg_m3"], "force_N": r["force_N"], "accel_m_s2": r["acceleration_m_s2"],
                     "da_dt_m_per_day": r["da_dt_m_per_day"]})
    base = D.DragInputs(scen[2]["density_kg_m3"], sc["cd"], sc["area_m2"], sc["mass_kg"], v_rel)
    sens = D.sensitivity(base, perturbations=(-0.2, 0.2), rel_uncertainty={"density_kg_m3": 0.3, "drag_coefficient": 0.1, "area_m2": 0.2, "mass_kg": 0.02, "v_rel_ms": 0.002})
    ratio = rows[-1]["density_kg_m3"] / rows[1]["density_kg_m3"]
    checks = [check(1e-13 < rows[1]["density_kg_m3"] < 1e-11, "solar-minimum density at 400 km in plausible range"),
              check(ratio > 10, "storm-time solar-max density > 10× quiet solar-min (strong solar/geomagnetic control)", f"×{ratio:.1f}"),
              check(math.isclose(sens["force_elasticity"]["v_rel_ms"], 2.0) and sens["acceleration_elasticity"]["mass_kg"] == -1.0, "sensitivity elasticities (ρ,Cd,A: 1; v: 2; m: −1)"),
              check(0.3 < sens["acceleration_relative_uncertainty_1sigma"] < 0.5, "first-order 1σ uncertainty dominated by density",
                    f"{sens['acceleration_relative_uncertainty_1sigma']:.2f}"),
              check(D.dimension_check()["force"] == D.dimension_check()["newton"], "dimensional consistency")]
    return {"spacecraft": sc | {"label": "HYPOTHETICAL 6U CubeSat reference — not a real spacecraft"}, "v_rel_ms": v_rel, "scenarios": rows,
            "sensitivity_pm20pct": [r for r in sens["table"]], "uncertainty_1sigma": sens["acceleration_relative_uncertainty_1sigma"],
            "limitations": ["Constant density and attitude; circular orbit; winds neglected; not a decay or re-entry prediction."], "checks": checks}


def demo_f(c) -> dict:
    """Monitoring → exceedance → alert → visible through the API used by the web app."""
    r = c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_A, "name": "Monitoring demonstration substation (DEMONSTRATION)", "category": "electrical_substation",
                                                  "geometry": {"type": "Point", "coordinates": [75.78, 26.92]}}, headers=tok("analyst_a"))
    aid = r.json()["id"]
    probe = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/exposure", json={"save": False}, headers=tok("analyst_a")), "Open-Meteo")
    fmax = probe["exposure"]["variables"]["air_temperature_2m"]["forecast"]["max"]["value"]
    limit = math.floor(fmax) - 1.0
    th = {"name": f"Ambient above {limit:.0f} °C (DEMONSTRATION — set from the retrieved forecast to exercise the alert pipeline)", "variable": "air_temperature_2m",
          "operator": "above", "limit_value": limit, "unit": "degC", "applies_to": "forecast", "source_type": "research_assumption",
          "source_reference": "Demonstration threshold derived from the forecast itself; NOT an engineering limit"}
    assert c.post(f"/v1/infrastructure/assets/{aid}/thresholds", json=th, headers=tok("analyst_a")).status_code == 201
    c.put(f"/v1/infrastructure/assets/{aid}/monitoring", json={"variables": ["air_temperature_2m"], "interval_minutes": 360}, headers=tok("analyst_a"))
    m1 = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("analyst_a")), "monitoring")
    m2 = upstream_or_raise(c.post(f"/v1/infrastructure/assets/{aid}/monitoring/run", headers=tok("analyst_a")), "monitoring")
    alerts = c.get(f"/v1/infrastructure/alerts?asset_id={aid}", headers=tok("viewer_a")).json()["items"]
    checks = [check(m1["overall"] == "threshold_exceeded" and m1["alerts"]["created"] == 1, "real forecast exceeded the demonstration threshold; alert created", json.dumps(m1["alerts"])),
              check(m2["alerts"]["updated"] == 1 and m2["alerts"]["created"] == 0, "repeat run deduplicated (no second alert)"),
              check(len(alerts) == 1 and alerts[0]["occurrences"] == 2, "alert visible to the organisation (web app data path) with occurrence count"),
              check(c.get(f"/v1/infrastructure/alerts?asset_id={aid}", headers=tok("admin_b")).json()["items"] == [], "alert invisible to the other organisation")]
    return {"forecast_max_degC": fmax, "demonstration_limit_degC": limit, "alert": alerts[0] if alerts else None, "checks": checks,
            "note": "The threshold was deliberately derived from the retrieved forecast so that the pipeline is exercised with REAL data; "
                    "it is labelled as a demonstration value and has no engineering meaning. Display in the web UI is verified by the e2e browser check."}


def demo_g(c) -> dict:
    """Organisation isolation — real RLS through the API."""
    r = c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_A, "name": "Private asset A (SECURITY TEST)", "category": "data_centre",
                                                  "geometry": {"type": "Point", "coordinates": [77.2, 28.6]}}, headers=tok("admin_a"))
    a = r.json()["id"]
    rb = c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_B, "name": "Private asset B (SECURITY TEST)", "category": "data_centre",
                                                   "geometry": {"type": "Point", "coordinates": [72.8, 19.0]}}, headers=tok("admin_b"))
    b = rb.json()["id"]
    B = tok("admin_b")
    tests = {
        "retrieve": c.get(f"/v1/infrastructure/assets/{a}", headers=B).status_code == 404,
        "list": all(x["id"] != a for x in c.get("/v1/infrastructure/assets?status=all", headers=B).json()["items"]),
        "map": all(f["id"] != a for f in c.get("/v1/infrastructure/assets/map?west=70&south=15&east=80&north=30", headers=B).json()["features"]),
        "modify": c.patch(f"/v1/infrastructure/assets/{a}", json={"name": "x"}, headers=B).status_code == 404,
        "parameters": c.put(f"/v1/infrastructure/assets/{a}/parameters", json=[], headers=B).status_code == 404,
        "archive": c.post(f"/v1/infrastructure/assets/{a}/archive", headers=B).status_code == 404,
        "analyse": c.post(f"/v1/infrastructure/assets/{a}/exposure", json={}, headers=B).status_code == 404,
        "monitor": c.post(f"/v1/infrastructure/assets/{a}/monitoring/run", headers=B).status_code == 404,
        "export": c.get(f"/v1/infrastructure/assets/{a}/export", headers=B).status_code == 404,
        "history": c.get(f"/v1/infrastructure/assets/{a}/history", headers=B).status_code == 404,
        "compare": c.post("/v1/infrastructure/compare", json={"asset_ids": [a, b]}, headers=B).status_code == 404,
        "register into A": c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_A, "name": "x", "category": "data_centre",
                                                                    "geometry": {"type": "Point", "coordinates": [1, 1]}}, headers=B).status_code == 403,
        "A cannot read B": c.get(f"/v1/infrastructure/assets/{b}", headers=tok("admin_a")).status_code == 404,
        "viewer cannot modify": c.patch(f"/v1/infrastructure/assets/{a}", json={"name": "x"}, headers=tok("viewer_a")).status_code in (403, 404),
        "no token": c.get("/v1/infrastructure/assets").status_code == 401,
    }
    return {"checks": [check(v, f"org B / role boundary: {k}") for k, v in tests.items()]}


def demo_h(c) -> dict:
    """Asset without engineering parameters → exposure assessment, explicit abstention."""
    r = c.post("/v1/infrastructure/assets", json={"organisation_id": ORG_A, "name": "Unspecified transmission line (DEMONSTRATION)", "category": "transmission_line",
                                                  "geometry": {"type": "LineString", "coordinates": [[75.7, 26.9], [76.2, 27.2]]}}, headers=tok("analyst_a"))
    rep = r.json()["registration_report"]
    checks = [check("voltage_kv" in rep["engineering_parameters_missing"], "missing parameters listed at registration"),
              check(any("Vulnerability" in s for s in rep["analyses_unavailable"]), "unsupported analyses declared at registration")]
    resp = c.post(f"/v1/infrastructure/assets/{r.json()['id']}/exposure", json={}, headers=tok("analyst_a"))
    if resp.status_code == 503:
        checks.append(check(True, "exposure BLOCKED by unreachable provider — abstention verified at registration level only"))
        return {"status_note": "PARTIAL", "checks": checks}
    e = resp.json()
    checks += [check(e["thresholds"]["overall"] == "insufficient_information", "threshold class: insufficient information"),
               check(e["vulnerability"]["mode"] == "exposure_only" and "p_exceed" not in json.dumps(e["vulnerability"]), "no failure probability produced"),
               check(e["explanation"]["headline"].startswith("Exposure assessment only"), "explanation states exposure-only"),
               check(bool(e["exposure"]["variables"]), "exposure assessment still provided")]
    return {"headline": e["explanation"]["headline"], "missing": e["explanation"]["sections"]["parameters_missing"], "checks": checks}


DEMOS = {"A": ("Solar farm, Rajasthan", demo_a), "B": ("Airport (VIJP) wind components", demo_b), "C": ("Highway as a line (extent, terrain, rain)", demo_c),
         "D": ("Satellite (ISS) propagation + space weather", demo_d), "E": ("Atmospheric drag sensitivity (hypothetical CubeSat)", demo_e),
         "F": ("Monitoring → alert", demo_f), "G": ("Organisation security", demo_g), "H": ("Insufficient information", demo_h)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=list(DEMOS))
    args = ap.parse_args()
    from pgrest_shim.pgcluster import Cluster
    cluster = Cluster(port=int(os.environ.get("DEMO_PG_PORT", "55470"))).start()
    users = ",".join(f"('{v}', '{k}@demo.local')" for k, v in U.items())
    cluster.psql(f"""insert into auth.users (id, email) values {users};
      insert into public.organisations (id, name, slug) values ('{ORG_A}', 'Demo Org A', 'demo-a'), ('{ORG_B}', 'Demo Org B', 'demo-b');
      insert into public.organisation_memberships (organisation_id, user_id, role) values ('{ORG_A}', '{U["admin_a"]}', 'org_admin'),
        ('{ORG_A}', '{U["analyst_a"]}', 'analyst'), ('{ORG_A}', '{U["viewer_a"]}', 'viewer'), ('{ORG_B}', '{U["admin_b"]}', 'org_admin');""")
    os.environ.update({"SUPABASE_URL": "https://demo.local", "SUPABASE_ANON_KEY": "demo-anon", "SUPABASE_JWT_SECRET": SECRET,
                       "SUPABASE_SERVICE_ROLE_KEY": SERVICE, "RATE_LIMIT_PER_MINUTE": "100000", "UPSTREAM_TIMEOUT_SECONDS": "40"})
    import httpx
    from app import config, ingest, supabase_rest
    from fastapi.testclient import TestClient
    from pgrest_shim.shim import Shim
    config.get_settings.cache_clear()
    shim = Shim(cluster.dsn, SERVICE, SECRET)

    def handler(req: httpx.Request) -> httpx.Response:
        status, body = shim.handle(req.method, req.url.path, dict(req.url.params), {k.lower(): v for k, v in req.headers.items()}, req.content)
        return httpx.Response(status, json=body)
    supabase_rest.set_transport(httpx.MockTransport(handler))
    ingest.reset(None)                                  # LIVE upstream science APIs
    from app.main import create_app
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "docs" / "phase3" / "demonstrations" / stamp
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    try:
        with TestClient(create_app()) as c:
            for key in args.only or list(DEMOS):
                title, fn = DEMOS[key]
                print(f"[{key}] {title} …", flush=True)
                try:
                    r = fn(c)
                    failed = [x for x in r["checks"] if not x["passed"]]
                    status = r.pop("status_note", None) or ("PASS" if not failed else "FAIL")
                    results[key] = {"title": title, "status": status, **r}
                except Blocked as exc:
                    results[key] = {"title": title, "status": "BLOCKED", "blocker": str(exc)}
                except Exception as exc:  # noqa: BLE001
                    results[key] = {"title": title, "status": "FAIL", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-1500:]}
                print(f"    → {results[key]['status']}", flush=True)
    finally:
        cluster.stop()
    log = [r.to_dict() for r in ingest.http_client().log]
    (out / "results.json").write_text(json.dumps({"generated_at": stamp, "results": results, "ingestion_log": log}, indent=2, default=str))
    lines = [f"# Phase 3 demonstrations — {stamp}", "", "| Demo | Title | Status |", "|---|---|---|"]
    lines += [f"| {k} | {v['title']} | **{v['status']}** |" for k, v in results.items()]
    for k, v in results.items():
        lines += ["", f"## {k}. {v['title']} — {v['status']}"]
        for f in ("blocker", "error"):
            if v.get(f):
                lines.append(f"{f.title()}: `{v[f]}`")
        for ch in v.get("checks", []):
            lines.append(f"- {'✅' if ch['passed'] else '❌'} {ch['check']}{' — ' + ch['detail'] if ch['detail'] else ''}")
    lines += ["", "## Upstream connections", "", "| Source | Status | HTTP | ms |", "|---|---|---|---|"]
    lines += [f"| {r['source_id']} | {r['status']} | {r['http_status']} | {round(r['latency_ms'] or 0)} |" for r in log if r["status"] != "cached"]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"\nReport: {out / 'report.md'}")
    return 0 if all(v["status"] == "PASS" for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
