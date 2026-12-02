#!/usr/bin/env python3
"""Voyed Aether — Phase 2 real-data demonstrations A–F and scientific validation report.

Runs directly against the live providers with the platform's own adapters and engines (no Supabase needed).
Every demonstration records PASS / FAIL / BLOCKED with the exact reason. Nothing is substituted when a
provider is unreachable. Fixtures are never used here, except to compare transcribed reference values
against the live response.

  python scripts/run_demonstrations.py                       # all demos
  python scripts/run_demonstrations.py --only D E            # a subset
Outputs: docs/phase2/demonstrations/<UTC timestamp>/{report.md, results.json, artefacts}
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import sys
import traceback
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engines"))

from aether_engines.atmospheric import env001, stats, validation  # noqa: E402
from aether_engines.orbital_mechanics import propagation as orb  # noqa: E402
from aether_engines.space_weather import sw001  # noqa: E402
from aether_engines.space_weather.kp import classify_kp  # noqa: E402
from aether_ingest import HttpClient, HttpConfig, IngestError, build_adapters, credentials_from_env  # noqa: E402
from aether_ingest.model import BBox, GeoPoint  # noqa: E402

FX = ROOT / "engines" / "tests" / "fixtures"
INDIA_CITIES = [("Jabalpur", 23.1815, 79.9864), ("New Delhi", 28.6139, 77.2090), ("Mumbai", 19.0760, 72.8777), ("Chennai", 13.0827, 80.2707)]


class Blocked(Exception):
    pass


def check(cond: bool, name: str, detail: str = "") -> dict:
    return {"check": name, "passed": bool(cond), "detail": detail}


def rng(vals, lo, hi):
    v = [x for x in vals if x is not None]
    return bool(v) and all(lo <= x <= hi for x in v)


async def demo_a(ad, out: Path) -> dict:
    """Earth atmospheric analysis over India: model output with sources and timestamps, plus a reanalysis cross-check."""
    om, power = ad["open-meteo"], ad["nasa-power"]
    rows, checks = [], []
    for name, lat, lon in INDIA_CITIES:
        b = await om.forecast(GeoPoint(lat, lon), ["air_temperature_2m", "precipitation", "wind_speed_10m", "pressure_msl"], past_days=1, forecast_days=2, model="gfs")
        now = b.provenance.retrieved_at
        latest = {}
        for v in ("air_temperature_2m", "precipitation", "wind_speed_10m", "pressure_msl"):
            past = [o for o in b.series(v) if o.time <= now and o.value is not None]
            latest[v] = (past[-1].value, past[-1].time.isoformat(), str(past[-1].kind)) if past else None
        rows.append({"city": name, "lat": lat, "lon": lon, "latest_model_values": latest, "source": b.provenance.underlying_system, "retrieved_at": now.isoformat(),
                     "missing": b.missing_variables})
        checks += [check(rng([o.value for o in b.series("air_temperature_2m")], -30, 55), f"{name}: temperature within −30…55 °C"),
                   check(rng([o.value for o in b.series("pressure_msl")], 900, 1060), f"{name}: MSL pressure within 900…1060 hPa"),
                   check(rng([o.value for o in b.series("wind_speed_10m")], 0, 80), f"{name}: wind 0…80 m/s (converted from km/h by request unit)"),
                   check(rng([o.value for o in b.series("precipitation")], 0, 500), f"{name}: precipitation ≥ 0 mm"),
                   check(all(o.time.tzinfo is not None for o in b.observations), f"{name}: all timestamps timezone-aware UTC"),
                   check({str(o.kind) for o in b.observations} <= {"model_output", "forecast"}, f"{name}: labelled model output / forecast, never observation")]
    grid = await om.grid([20.0 + 2 * i for i in range(4) for _ in range(4)], [76.0 + 2 * j for _ in range(4) for j in range(4)], "air_temperature_2m", "gfs")
    checks.append(check(sum(p["value"] is not None for p in grid["points"]) >= 12, "regional 4×4 GFS sample over central India returned values"))
    # Cross-check two independent reanalyses (ERA5 via Open-Meteo vs MERRA-2 via NASA POWER) for Delhi, 1–31 May 2024 daily Tmax.
    era5 = await om.archive_hourly(GeoPoint(28.6139, 77.2090), ["air_temperature_2m"], date(2024, 5, 1), date(2024, 5, 31))
    by_day: dict[date, list[float]] = {}
    for o in era5.series("air_temperature_2m"):
        if o.value is not None:
            by_day.setdefault(o.time.date(), []).append(o.value)
    era5_tmax = {d: max(v) for d, v in by_day.items() if len(v) >= 20}
    p = await power.daily(GeoPoint(28.6139, 77.2090), ["air_temperature_2m_max"], date(2024, 5, 1), date(2024, 5, 31))
    merra = {o.time.date(): o.value for o in p.series("air_temperature_2m_max") if o.value is not None}
    common = sorted(set(era5_tmax) & set(merra))
    diffs = [era5_tmax[d] - merra[d] for d in common]
    mae = sum(abs(x) for x in diffs) / len(diffs) if diffs else None
    rmse = math.sqrt(sum(x * x for x in diffs) / len(diffs)) if diffs else None
    checks.append(check(mae is not None and mae < 3.0, "ERA5 vs MERRA-2 daily Tmax (Delhi, May 2024) agree within MAE < 3 °C",
                        f"n={len(common)}, MAE={mae and round(mae, 2)} °C, RMSE={rmse and round(rmse, 2)} °C, bias={diffs and round(sum(diffs) / len(diffs), 2)} °C"))
    return {"rows": rows, "grid_points": len(grid["points"]), "cross_check": {"n_days": len(common), "mae_degC": mae, "rmse_degC": rmse,
            "note": "Two reanalyses on different grids — agreement indicates consistency, not accuracy against stations (no station data source integrated)."},
            "checks": checks}


async def demo_b(ad, out: Path) -> dict:
    """Sentinel-2 L2A NDVI/NDWI for a ~10 km × 10 km window around Jabalpur."""
    from aether_engines.earth_observation import raster
    bbox = BBox(79.93, 23.13, 80.03, 23.23)
    end = date.today()
    res = await ad["earth-search-s2"].search(bbox, end - timedelta(days=90), end, max_cloud=15, limit=5)
    if not res["items"]:
        raise Blocked("No Sentinel-2 scene with < 15 % cloud in the last 90 days for the window")
    item = res["items"][0]
    try:
        meta = await asyncio.to_thread(raster.process_s2_indices, item, tuple(bbox.as_list()), str(out / "sentinel2"))
    except Exception as exc:  # rasterio/GDAL HTTP errors reading the COGs
        if "CURL" in str(exc) or "HTTP" in str(exc):
            raise Blocked(f"COG read failed (sentinel-cogs.s3.us-west-2.amazonaws.com): {exc}") from exc
        raise
    nd = meta["results"]["ndvi"]
    w, s, e, n = nd["bounds_lonlat"]
    checks = [check(w >= bbox.west - 0.01 and e <= bbox.east + 0.01 and s >= bbox.south - 0.01 and n <= bbox.north + 0.01, "output raster bounds aligned with requested bbox (±0.01°)", str(nd["bounds_lonlat"])),
              check(-1 <= (nd["stats"].get("min") or 0) and (nd["stats"].get("max") or 0) <= 1, "NDVI within [−1, 1]"),
              check(nd["stats"]["valid_pixels"] > 0, "valid (cloud-free) pixels present", f"missing {nd['stats']['missing_pct']} %"),
              check("scl_class_pct" in meta["quality"], "SCL quality layer applied")]
    return {"item": {k: item[k] for k in ("id", "datetime", "cloud_cover", "epsg", "processing_baseline")}, "result": meta, "checks": checks}


async def demo_c(ad, out: Path) -> dict:
    """Current solar wind, IMF and geomagnetic conditions with SW-001 interpretation."""
    a = ad["noaa-swpc"]
    kp, wind, mag, _xr, pr = await a.kp(), await a.solar_wind(24), await a.imf(24), await a.xray(), await a.protons()
    flares, _ = await a.flares()
    alerts, _ = await a.alerts(20)
    scales, _ = await a.scales()

    def ser(b, v):
        return [(o.time, o.value) for o in b.series(v)]
    res = sw001.analyse(kp=ser(kp, "kp_index"), kp_source="noaa-swpc", official_flares=flares, xray_source="noaa-swpc", protons=ser(pr, "proton_flux_ge10mev"),
                        protons_source="noaa-swpc", speed=ser(wind, "solar_wind_speed"), speed_source="noaa-swpc", bz=ser(mag, "imf_bz_gsm"), bz_source="noaa-swpc", alerts=alerts)
    sp = [v for _, v in ser(wind, "solar_wind_speed") if v is not None]
    bz = [v for _, v in ser(mag, "imf_bz_gsm") if v is not None]
    kpv = [v for _, v in ser(kp, "kp_index") if v is not None]
    summary = (f"Solar wind speed median {sorted(sp)[len(sp) // 2]:.0f} km/s (max {max(sp):.0f}); Bz range {min(bz):.1f} to {max(bz):.1f} nT; "
               f"latest Kp {kpv[-1]:.2f} ({classify_kp(kpv[-1])[1]}); official NOAA scales now R{scales['R']} S{scales['S']} G{scales['G']}.") if sp and bz and kpv else "Insufficient data"
    checks = [check(rng(sp, 200, 1500), "solar wind speed within 200–1500 km/s"), check(rng([v for _, v in ser(wind, "proton_density")], 0, 150), "proton density within 0–150 cm⁻³"),
              check(rng(bz, -100, 100), "Bz within ±100 nT"), check(wind.freshness()["status"] == "fresh", "L1 data fresh (< 30 min)", json.dumps(wind.freshness())),
              check(all(o.kind == "direct_observation" for o in wind.observations), "solar wind labelled direct observation"),
              check(all(o.index_status == "realtime_estimate" for o in kp.observations), "SWPC Kp labelled real-time estimate")]
    return {"summary": summary, "official_scales": scales, "sw001": res, "checks": checks}


async def demo_d(ad, out: Path) -> dict:
    """May 2024 storm: definitive GFZ Kp + Kyoto Dst through SW-001, compared with official records."""
    start, end = datetime(2024, 5, 10, tzinfo=UTC), datetime(2024, 5, 12, 21, tzinfo=UTC)
    kp = await ad["gfz-kp"].kp(start, end)
    dst = await ad["wdc-kyoto-dst"].month(2024, 5)
    dst_w = [(o.time, o.value) for o in dst.observations if datetime(2024, 5, 10, tzinfo=UTC) <= o.time < datetime(2024, 5, 13, tzinfo=UTC)]
    res = sw001.analyse(kp=[(o.time, o.value) for o in kp.observations], kp_source="gfz-kp",
                        kp_status="definitive" if all(o.index_status == "definitive" for o in kp.observations) else "provisional",
                        dst=dst_w, dst_source="wdc-kyoto-dst", dst_status=str(dst.observations[0].index_status))
    storms = [d for d in res["detections"] if d["event_type"] == "geomagnetic_storm"]
    fx = json.loads((FX / "gfz_kp_2024-05-10_12.json").read_text())
    live = {o.time.strftime("%Y-%m-%dT%H:%M:%SZ"): o.value for o in kp.observations}
    mism = [t for t, v in zip(fx["datetime"], fx["Kp"], strict=True) if t in live and abs(live[t] - v) > 1e-6]
    checks = [check(bool(storms) and storms[0]["level"] == "G5", "SW-001 classifies the storm as G5 — matches NOAA SWPC official G5 (first since Oct 2003)",
                    storms[0]["level"] if storms else "no storm detected"),
              check(max(o.value for o in kp.observations) == 9.0, "definitive Kp maximum = 9.0 (GFZ)"),
              check(res["dst_summary"] is not None and res["dst_summary"]["min_dst_nT"] <= -350, "Dst minimum ≤ −350 nT (published values −406 provisional / −412 nT)",
                    json.dumps(res["dst_summary"])),
              check(not mism, "transcribed GFZ fixture matches live values", f"mismatched intervals: {mism}")]
    return {"sw001": res, "official_record": {"noaa_swpc": "G5 (Extreme) conditions observed 10 May 2024, 22:54 UTC (18:54 EDT); first G5 since Oct 2003",
                                              "note": "SWPC's real-time estimated Kp reached 9 during the 21–24 UTC interval; GFZ definitive Kp = 9.0 first in 00–03 UTC 11 May — the scales agree, timing differs by product."},
            "checks": checks}


async def demo_e(ad, out: Path) -> dict:
    """Orbital elements for selected public satellites, SGP4 propagation and reference checks."""
    from sgp4.api import Satrec, jday
    targets = {25544: "ISS", 20580: "Hubble Space Telescope", 44804: "CARTOSAT-3", 41752: "INSAT-3DR"}
    rows, checks = [], []
    now = datetime.now(UTC)
    for nid, label in targets.items():
        try:
            recs, prov, _ = await ad["celestrak-gp"].by_norad(nid)
        except IngestError as exc:
            rows.append({"norad_id": nid, "label": label, "error": str(exc)})
            continue
        objs, errs = orb.objects_from_omm(recs[:1])
        if not objs:
            rows.append({"norad_id": nid, "label": label, "error": str(errs)})
            continue
        o = objs[0]
        p = orb.orbital_parameters(o)
        st = orb.propagate(o, [now])[0]
        jd, fr = jday(now.year, now.month, now.day, now.hour, now.minute, now.second + now.microsecond / 1e6)
        e, r, _v = o.satrec.sgp4(jd, fr)
        from skyfield.api import EarthSatellite, load
        ts = load.timescale(builtin=True)
        r_sky = EarthSatellite.from_satrec(o.satrec, ts).at(ts.from_datetime(now)).position.km
        dr = abs(math.dist((0, 0, 0), r) - math.dist((0, 0, 0), r_sky))
        rows.append({"norad_id": nid, "label": label, "params": p, "position": {"lat": st.latitude_deg, "lon": st.longitude_deg, "alt_km": st.altitude_km},
                     "element_age_days": orb.element_age_days(o, now), "provenance": prov})
        checks += [check(e == 0 and dr < 1e-3, f"{label}: Skyfield and direct sgp4 radii agree (< 1 m)", f"Δ={dr * 1000:.3f} m"),
                   check(p["perigee_altitude_km"] - 50 <= st.altitude_km <= p["apogee_altitude_km"] + 50, f"{label}: propagated altitude within perigee–apogee band"),
                   check(abs(st.latitude_deg) <= p["inclination_deg"] + 0.5 or p["inclination_deg"] > 90, f"{label}: |latitude| ≤ inclination"),
                   check(orb.element_age_days(o, now) < 7, f"{label}: element set younger than 7 days", f"{orb.element_age_days(o, now):.2f} d")]
    if not any("params" in r for r in rows):
        raise Blocked("No element sets retrieved from CelesTrak: " + "; ".join(f"{r['norad_id']}: {r.get('error')}" for r in rows))
    s = Satrec.twoline2rv("1 00005U 58002B   00179.78495062  .00000023  00000-0  28098-4 0  4753", "2 00005  34.2682 348.7242 1859667 331.7664  19.3264 10.82419157413667")
    _e, r0, _v0 = s.sgp4_tsince(0.0)
    checks.append(check(max(abs(a - b) for a, b in zip(r0, (7022.46529266, -1400.08296755, 0.03995155), strict=True)) < 1e-6, "Vallado et al. (2006) reference case 00005 reproduced to < 1 mm"))
    return {"satellites": rows, "frame": orb.FRAME_NOTE, "checks": checks}


async def demo_f(ad, out: Path) -> dict:
    """Delhi heatwave, May–June 2024 (NASA POWER, reference 1991–2020) through ENV-001."""
    pt = GeoPoint(28.6139, 77.2090)
    power = ad["nasa-power"]
    vars_ = ["air_temperature_2m_max", "precipitation", "surface_pressure"]
    analysis = await power.daily(pt, vars_, date(2024, 5, 1), date(2024, 6, 30))
    history = await power.daily(pt, vars_, date(1991, 1, 1), date(2020, 12, 31))

    def daily(b, v):
        return [(o.time.date(), o.value) for o in b.series(v)]
    res = env001.analyse({"latitude": pt.latitude, "longitude": pt.longitude, "name": "New Delhi (grid cell)"},
                         {v: daily(analysis, v) for v in vars_}, {v: daily(history, v) for v in vars_}, ["nasa-power"], india_plains=True)
    heat = [d for d in res["detections"] if d["event_type"] == "extreme_heat"]
    reported = (date(2024, 5, 16), date(2024, 5, 31))  # IMD DG: heatwave conditions over NW & central India from 16 May; easing after 30 May
    overlap = [d for d in heat if date.fromisoformat(d["observation_period"]["start"]) <= reported[1] and date.fromisoformat(d["observation_period"]["end"]) >= reported[0]]
    truth = {reported[0] + timedelta(days=i) for i in range((reported[1] - reported[0]).days + 1)}
    cmp = validation.compare_methods(daily(analysis, "air_temperature_2m_max"), daily(history, "air_temperature_2m_max"), truth, fixed_threshold=45.0)
    checks = [check(bool(overlap), "ENV-001 detected extreme heat overlapping the IMD-reported 16–31 May 2024 heatwave period",
                    "; ".join(f"{d['observation_period']['start']}→{d['observation_period']['end']}" for d in heat) or "no heat detections"),
              check(stats.reference_years(daily(history, "air_temperature_2m_max")) >= 25, "≥ 25 reference years available")]
    return {"env001": res, "method_comparison": cmp, "reference_event": {"source": "IMD Director General statement (29 May 2024): heatwave conditions over northwest and central India from 16 May; "
            "Safdarjung recorded 14 heatwave days 1 Mar–20 Jun 2024 (IMD data reported by Hindustan Times)",
            "label_caveat": "Exact station heatwave dates were not available; the 16–31 May window is an approximate regional label, so precision/recall are indicative only."},
            "checks": checks}


DEMOS = {"A": ("Earth atmospheric analysis (India)", demo_a), "B": ("Satellite Earth observation (Sentinel-2 NDVI/NDWI)", demo_b),
         "C": ("Current space weather", demo_c), "D": ("Historical geomagnetic storm (May 2024)", demo_d),
         "E": ("Orbital visualisation data", demo_e), "F": ("Environmental anomaly detection (Delhi heatwave 2024)", demo_f)}


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", choices=list(DEMOS))
    args = ap.parse_args()
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    out = ROOT / "docs" / "phase2" / "demonstrations" / stamp
    out.mkdir(parents=True, exist_ok=True)
    http = HttpClient(HttpConfig(timeout_s=60, retries=2))
    ad = build_adapters(http, credentials_from_env())
    results = {}
    for key in args.only or list(DEMOS):
        title, fn = DEMOS[key]
        print(f"[{key}] {title} …", flush=True)
        try:
            r = await fn(ad, out)
            failed = [c for c in r["checks"] if not c["passed"]]
            results[key] = {"title": title, "status": "PASS" if not failed else "FAIL", **r}
        except Blocked as exc:
            results[key] = {"title": title, "status": "BLOCKED", "blocker": str(exc)}
        except IngestError as exc:
            results[key] = {"title": title, "status": "BLOCKED", "blocker": f"{type(exc).__name__}: {exc}"}
        except Exception as exc:  # noqa: BLE001 — report everything
            results[key] = {"title": title, "status": "FAIL", "error": f"{type(exc).__name__}: {exc}", "traceback": traceback.format_exc()[-2000:]}
        print(f"    → {results[key]['status']}", flush=True)
    log = [r.to_dict() for r in http.log]
    (out / "results.json").write_text(json.dumps({"generated_at": stamp, "results": results, "ingestion_log": log}, indent=2, default=str))
    lines = [f"# Phase 2 demonstrations — {stamp}", "", "| Demo | Title | Status |", "|---|---|---|"]
    lines += [f"| {k} | {v['title']} | **{v['status']}** |" for k, v in results.items()]
    for k, v in results.items():
        lines += ["", f"## {k}. {v['title']} — {v['status']}"]
        if v.get("blocker"):
            lines.append(f"Blocker: `{v['blocker']}`")
        if v.get("error"):
            lines.append(f"Error: `{v['error']}`")
        for c in v.get("checks", []):
            lines.append(f"- {'✅' if c['passed'] else '❌'} {c['check']}{' — ' + c['detail'] if c['detail'] else ''}")
        if v.get("summary"):
            lines.append(f"\nObserved conditions: {v['summary']}")
    lines += ["", "## Connections", "", "| Source | URL | Status | HTTP | ms |", "|---|---|---|---|---|"]
    lines += [f"| {r['source_id']} | {r['url'][:90]} | {r['status']} | {r['http_status']} | {round(r['latency_ms'] or 0)} |" for r in log if r["status"] != "cached"]
    (out / "report.md").write_text("\n".join(lines) + "\n")
    print(f"\nReport: {out / 'report.md'}")
    return 0 if all(v["status"] == "PASS" for v in results.values()) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
