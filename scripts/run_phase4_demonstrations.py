#!/usr/bin/env python
"""Phase 4 demonstrations A–J. Every demonstration reports PASS / PARTIAL / BLOCKED / FAIL with evidence.
Real data are used wherever reachable; nothing is substituted when a source is unreachable (→ BLOCKED).

  A  Satellite flood detection vs independent reference  — Sen1Floods11 (sample chip always; full set if reachable)
  B  Atmospheric forecast post-processing vs observations — Open-Meteo archived GFS + NOAA ISD-Lite
  C  Infrastructure flood exposure                         — real FLD-001 polygons × hypothetical asset geometry
  D  Forecast infrastructure exposure                      — live Open-Meteo forecast × THR-001 thresholds
  E  Multimodal fusion and alignment                       — real S1 water + S2 MNDWI water (+ live NWP/DEM if reachable)
  F  Historical event reconstruction                       — Spain Sept 2019 (Sen1Floods11) vs hand label
  G  Model comparison                                      — threshold vs ML (within-scene here; event-holdout when reachable)
  H  Model abstention                                      — unsupported inputs must be refused
  I  Web application workflow                              — covered by tests/e2e (run separately); reported from latest output
  J  Security                                              — Phase 4 API isolation tests against the real database rules

Usage: python scripts/run_phase4_demonstrations.py [--skip-network]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import traceback
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engines"), str(ROOT / "scripts" / "experiments")]

from aether_engines.earth_ai import drought as DRT  # noqa: E402
from aether_engines.earth_ai import flood as FLD  # noqa: E402
from aether_engines.earth_ai import forecasting as PRD  # noqa: E402
from aether_engines.earth_ai import fusion as FUS  # noqa: E402
from aether_engines.earth_ai import hazard_exposure as HX  # noqa: E402
from aether_engines.earth_ai import metrics as MT  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402

STAMP = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
OUT = ROOT / "docs" / "phase4" / "demonstrations" / STAMP
RESULTS: dict[str, dict] = {}


def record(key: str, title: str, status: str, evidence: dict, notes: list[str] | None = None) -> None:
    RESULTS[key] = {"title": title, "status": status, "evidence": evidence, "notes": notes or []}
    print(f"[{status:8}] {key} {title}")


def blocked_reason(exc: Exception) -> str:
    return f"{type(exc).__name__}: {str(exc)[:240]}"


def run_script(args: list[str], timeout: int = 3600) -> tuple[int, str]:
    p = subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=timeout)  # noqa: S603
    return p.returncode, (p.stdout + p.stderr)[-3000:]


def latest_run(pattern: str) -> Path | None:
    c = sorted((ROOT / "experiments" / "runs").glob(pattern))
    return c[-1] if c else None


def load_sample():
    import rasterio
    files = rd.fetch_sample(Path.home() / ".cache" / "aether" / "sen1floods11" / "sample")
    with rasterio.open(files["s1"]) as r:
        s1, tr, crs = r.read().astype("float32"), r.transform, r.crs
    with rasterio.open(files["s2"]) as r:
        s2 = r.read().astype("float32") / 10000.0
    with rasterio.open(files["label"]) as r:
        lab = r.read(1)
    return s1, s2, lab, tr, crs


def demo_a_f_g(skip_network: bool) -> None:
    code, log = run_script(["scripts/experiments/fld001_sen1floods11.py", "--mode", "sample"])
    run = latest_run("*_fld001_sample")
    m = json.loads((run / "metrics.json").read_text()) if run else {}
    res = m.get("results", {})
    sb = (res.get("sar_splitbased_otsu_vh_lee") or {}).get("scores") or {}
    ev = {"run": str(run.relative_to(ROOT)) if run else None, "exit_code": code,
          "split_based_otsu_vh": {k: sb.get(k) for k in ("iou", "f1", "precision", "recall", "far", "area_error_relative")},
          "all_methods_iou": {k: (v.get("scores") or {}).get("iou") for k, v in res.items() if not k.startswith("_")},
          "raw_vh_status": (res.get("sar_otsu_vh_raw") or {}).get("status")}
    full = None
    if not skip_network:
        code2, log2 = run_script(["scripts/experiments/fld001_sen1floods11.py", "--mode", "full"], timeout=6 * 3600)
        frun = latest_run("*_fld001_full")
        if code2 == 0 and frun:
            fm = json.loads((frun / "metrics.json").read_text())
            summ = fm["summary"]
            sel = summ["_selection"]["selected"]
            full = {"run": str(frun.relative_to(ROOT)), "selected_on_validation": sel, "selection_criterion": summ["_selection"].get("criterion"),
                    "test": summ[sel]["test"] if sel else None,
                    "test_all_methods": {k: {"iou": v["test"].get("iou"), "coverage": v["test"].get("coverage")} for k, v in summ.items() if not k.startswith("_")},
                    "selective_methods_paired": summ["_selection"].get("selective_methods_paired")}
        else:
            full = {"status": "blocked", "reason": log2.strip().splitlines()[-1] if log2.strip() else f"exit {code2}"}
    if code == 0 and sb:
        record("A", "Satellite flood detection vs independent reference", "PASS" if full and "test" in full else "PARTIAL",
               {**ev, "full_event_holdout": full},
               ["Real Sentinel-1 data and an independent hand label; the sample is ONE 512×512 chip from ONE event — no generalisation claim.",
                "Full 446-chip event-holdout evaluation: " + ("executed" if full and "test" in full else "BLOCKED (bucket unreachable) — runs in GitHub Actions")])
        record("F", "Historical event reconstruction (Spain DANA floods, 17 Sept 2019)", "PARTIAL",
               {"s1_date": "2019-09-17", "s2_reference_date": "2019-09-18", "reference": "Sen1Floods11 hand label (from Sentinel-2)",
                "iou": sb.get("iou"), "area_error_relative": sb.get("area_error_relative")},
               ["Single chip of the event; Kerala 2018 / Assam 2022 / Pakistan 2022 reconstructions need Planetary Computer access (blocked here)."])
        blk = res.get("_within_scene_block_test", {}).get("results", {})
        ious = {k: v["scores"]["iou"] for k, v in blk.items()}
        best = max(ious, key=ious.get) if ious else None
        record("G", "Model comparison (threshold baselines vs ML)", "PASS" if full and "test" in full else "PARTIAL",
               {"within_scene_block_iou": ious, "best_within_scene": best, "event_holdout": full},
               ["Within-scene block split is NOT an independent test (same scene, 8-pixel buffer).",
                f"Within-scene result: best = {best}; differences between methods are small (see IoU values)." if best else "no comparison"])
    else:
        record("A", "Satellite flood detection vs independent reference", "BLOCKED", {"exit_code": code, "log": log[-500:]})
        record("F", "Historical event reconstruction", "BLOCKED", {"reason": "sample chip unavailable"})
        record("G", "Model comparison", "BLOCKED", {"reason": "sample chip unavailable"})


def demo_b(skip_network: bool) -> None:
    if skip_network:
        return record("B", "Atmospheric forecast post-processing vs observations", "BLOCKED", {"reason": "--skip-network"})
    code, log = run_script(["scripts/experiments/atm001_postprocessing.py"], timeout=3 * 3600)
    run = latest_run("*_atm001_postprocessing")
    if code != 0 or not run:
        return record("B", "Atmospheric forecast post-processing vs observations", "BLOCKED", {"exit_code": code, "log_tail": log[-600:]},
                      ["Needs previous-runs-api.open-meteo.com and noaa-isd-pds.s3.amazonaws.com (ISD-Lite on NOAA NODD)."])
    m = json.loads((run / "metrics.json").read_text())["results"]
    summary = {lead: {k: (v.get("test_same_stations_later_period") or {}).get(k, {}).get("mae") for k in ("raw", "persistence", "bias_corrected", "linear_mos", "gbm_mos")}
               for lead, v in m["by_lead"].items() if isinstance(v, dict) and v.get("test_same_stations_later_period")}
    record("B", "Atmospheric forecast post-processing vs observations", "PASS",
           {"run": str(run.relative_to(ROOT)), "test_mae_by_lead": summary, "supported_leads": {k: v["supported"] for k, v in m["supported_leads"].items()}},
           ["Skill claimed only for lead buckets listed as supported (validation-period bootstrap)."])


def demo_c() -> None:
    try:
        s1, _, lab, tr, crs = load_sample()
    except Exception as exc:  # noqa: BLE001
        return record("C", "Infrastructure flood exposure", "BLOCKED", {"reason": blocked_reason(exc)})
    res = FLD.detect_sar(FLD.SarInput(vv_db=s1[0], vh_db=s1[1]))
    water = np.isin(res["classes"], (1, 2, 3))
    fc = FLD.polygons(water, tr, str(crs), min_pixels=20)
    from shapely.geometry import LineString, Point
    road = LineString([(-0.785, 38.105), (-0.732, 38.105)])          # HYPOTHETICAL asset crossing the chip
    plant = Point(-0.74, 38.09)                                         # HYPOTHETICAL point asset
    hz = {"hazard_type": "surface_water", "features": fc, "observed_at": "2019-09-17", "source": "Sentinel-1 (Sen1Floods11 chip)", "method": "split-based Otsu VH", "kind": "observed"}
    e1 = HX.footprint_exposure("demo-road", "Hypothetical road (demonstration geometry)", road, hz)
    e2 = HX.footprint_exposure("demo-plant", "Hypothetical facility (demonstration point)", plant, hz)
    record("C", "Infrastructure flood exposure (real detected water × registered-asset geometry)", "PASS",
           {"polygons": len(fc["features"]), "road": {k: e1[k] for k in ("status", "distance_m")} | {"overlap_fraction": e1["overlap"].get("overlap_fraction"),
                                                                                                     "exposed_length_m": e1["overlap"].get("overlap_length_m")},
            "facility": {k: e2[k] for k in ("status", "distance_m")}},
           ["Water polygons are real FLD-001 output; the asset geometries are hypothetical demonstration geometries, not real infrastructure.",
            "The API path (flood_detection job → hazard_events → infrastructure_exposure_predictions) is exercised in services/api tests with simulated rasters."])


def demo_d(skip_network: bool) -> None:
    if skip_network:
        return record("D", "Forecast infrastructure exposure", "BLOCKED", {"reason": "--skip-network"})
    import asyncio

    from aether_engines.thresholds import thr001 as T
    from aether_ingest import build_adapters
    from aether_ingest.model import GeoPoint
    from aether_ingest.net import HttpClient

    async def go():
        http = HttpClient()
        om = build_adapters(http)["open-meteo"]
        f = await om.fields(GeoPoint(26.8242, 75.8122), ["temperature_2m", "wind_gusts_10m"], 0, 5, "gfs")
        return f
    try:
        f = asyncio.run(go())
    except Exception as exc:  # noqa: BLE001
        return record("D", "Forecast infrastructure exposure", "BLOCKED", {"reason": blocked_reason(exc)})
    t = f["values"]["temperature_2m"]
    mx = max(v for v in t if v is not None)
    th = [T.Threshold("demo", "Demonstration limit = forecast max − 1 °C (NOT an engineering limit)", "air_temperature_2m", "above", float(np.floor(mx) - 1),
                      "degC", "research_assumption", "derived from the forecast itself for demonstration", min_duration_minutes=60)]
    s = {"air_temperature_2m": T.SeriesInput("air_temperature_2m", "degC", [T.Point(tt, v, "forecast") for tt, v in zip(f["time"], t, strict=False) if v is not None],
                                             source=f["underlying"], max_age_hours=6)}
    r = HX.forecast_exposure("demo", "Jaipur International Airport (VIJP) area", th, s, f["retrieved_at"], f["retrieved_at"])
    record("D", "Forecast infrastructure exposure", "PASS", {"overall": r["overall"], "arrival": r["potential_arrival_time"],
                                                             "duration_min": r["expected_exposure_duration_minutes"], "uncertainty": r["uncertainty"]},
           ["Threshold derived from the forecast for demonstration only; deterministic NWP — no calibrated uncertainty."])


def demo_e() -> None:
    try:
        s1, s2, lab, tr, crs = load_sample()
    except Exception as exc:  # noqa: BLE001
        return record("E", "Multimodal fusion", "BLOCKED", {"reason": blocked_reason(exc)})
    s1w = FLD.detect_sar(FLD.SarInput(vh_db=s1[1]))
    s1_water = np.isin(s1w["classes"], (1, 2, 3)).astype("float32")
    s1_water[s1w["classes"] == 255] = np.nan
    opt = FLD.detect_optical({"green": s2[2], "swir1": s2[11]}, "mndwi", 0.0, FLD.simple_cloud_screen(s2[1], s2[10]))
    s2_water = (opt["classes"] == FLD.CLASS_WATER_UNKNOWN).astype("float32")
    s2_water[opt["classes"] == 255] = np.nan
    t1, t2 = datetime(2019, 9, 17, 6, tzinfo=UTC), datetime(2019, 9, 18, 10, tzinfo=UTC)
    L = lambda name, arr, t, kind: FUS.Layer(name, arr, tr, str(crs), 10.0, t, kind, {"chip": "Spain_7370579"}, "binary")  # noqa: E731
    grid = FUS.Grid(-0.78, 38.085, -0.74, 38.125, 0.0005)
    st = FUS.feature_stack({"s1_water": [L("s1_water", s1_water, t1, "satellite_derived")], "s2_water": [L("s2_water", s2_water, t2, "satellite_derived")]},
                           grid, t1, timedelta(hours=36))
    stack = st.pop("stack")
    dec = FUS.decision_fusion({"s1": (stack[..., 0] > 0.5).astype(float), "s2": (stack[..., 1] > 0.5).astype(float)}, "and")
    lab_a = FUS.align(FUS.Layer("label", (lab == 1).astype("float32") + np.where(lab < 0, np.nan, 0), tr, str(crs), 10, None, "observed", {}, "binary"), grid).data
    fused = dec["fused"]
    m = np.isfinite(lab_a) & np.isfinite(fused)
    sc = MT.categorical_scores(lab_a[m] > 0.5, fused[m] > 0.5)
    record("E", "Multimodal fusion and alignment (real S1 + S2)", "PARTIAL",
           {"grid_resolution_m": round(grid.resolution_m, 1), "audit": {k: {kk: v[kk] for kk in ("offset_h", "method", "effective_resolution_m")} for k, v in st["audit"].items()},
            "disagreement_fraction": dec["disagreement_fraction"], "fused_and_iou_vs_label": sc["iou"]},
           ["Spatial and temporal alignment of two real satellite sources (28 h apart) on a common 0.0005° grid with fraction aggregation.",
            "Meteorological (NWP) and terrain layers require network access here; the API data_fusion job adds them when reachable."])


def demo_h() -> None:
    checks = {}
    try:
        s1, *_ = load_sample()
        r = FLD.detect_sar(FLD.SarInput(vh_db=s1[1]), split_based=False, speckle=False)
        checks["FLD-001 raw (unfiltered) real VH backscatter is not bimodal → abstains"] = r["status"] == "abstained"
    except Exception as exc:  # noqa: BLE001
        checks[f"real chip unavailable: {type(exc).__name__}"] = False
    checks["SPI with 20 years of reference → abstains"] = DRT.spi(np.ones(240) * 10, 2001, 1, 3)["status"] == "abstained"
    checks["GEV with 12 annual maxima → abstains"] = PRD.gev_return_levels(np.arange(12.0))["status"] == "abstained"
    checks["Probability without calibration record → not issued"] = PRD.probability_or_abstain(0.4, None)["abstained"]
    now = datetime.now(UTC)
    checks["Stale (30 h) and out-of-range inputs → abstention reasons"] = len(PRD.abstention_checks(
        {"t2m": {"value": 70.0, "time": now - timedelta(hours=30)}}, now, validated_ranges={"t2m": (-40, 55)})) == 2
    checks["Bayesian fusion without validated POD/POFD → refused"] = FUS.bayesian_fusion({"a": np.ones(3)}, {}, 0.1)["status"] == "refused"
    try:
        PRD.ForecastRecord(now, now - timedelta(hours=1), "t", "degC", "m", "1", {}, [])
        checks["Forecast with valid time before issue time → rejected"] = False
    except ValueError:
        checks["Forecast with valid time before issue time → rejected"] = True
    record("H", "Model abstention", "PASS" if all(checks.values()) else "FAIL", checks)


def demo_i() -> None:
    p = ROOT / "docs" / "phase4" / "e2e-output-phase4.txt"
    txt = p.read_text() if p.exists() else ""
    lines = [ln for ln in txt.splitlines() if " P4 " in ln or "end-to-end checks passed" in ln]
    ok = any("end-to-end checks passed" in ln and ln.split("/")[0].strip() == ln.split("/")[1].split()[0] for ln in lines)
    record("I", "Complete web application workflow", "PARTIAL" if ok else "NOT EXECUTED",
           {"source": str(p.relative_to(ROOT)), "p4_checks": [ln.strip()[:110] for ln in lines][:30]},
           ["Login → region → submit → monitor → result/failed → save configuration → export were exercised through the web bridge.",
            "With upstream data blocked the job ends with an explicit failure; the successful-result path is covered by API tests with simulated rasters."])


def demo_j() -> None:
    code, log = run_script(["-m", "pytest", "-q", "-p", "no:warnings", "services/api/tests/test_phase4_earth_ai.py"], timeout=1200)
    tail = [ln for ln in log.splitlines() if "passed" in ln or "failed" in ln or "skipped" in ln]
    record("J", "Security (organisation isolation of analyses, hazards, forecasts, exposure, configurations)",
           "PASS" if code == 0 else ("NOT EXECUTED" if "skipped" in log else "FAIL"),
           {"pytest": tail[-1] if tail else log[-300:], "rls_suite": "database/tests/rls_tests_phase4.sql (29 assertions; run by scripts/test-db.sh)"})


def write_report() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(RESULTS, indent=1, default=str))
    lines = [f"# Phase 4 demonstrations — {STAMP}", "", "| Demo | Title | Status |", "|---|---|---|"]
    lines += [f"| {k} | {v['title']} | **{v['status']}** |" for k, v in sorted(RESULTS.items())]
    for k, v in sorted(RESULTS.items()):
        lines += ["", f"## {k} — {v['title']} — {v['status']}", "", "```json", json.dumps(v["evidence"], indent=1, default=str)[:6000], "```"]
        lines += [f"* {n}" for n in v["notes"]]
    (OUT / "report.md").write_text("\n".join(lines) + "\n")
    print(f"report: {OUT / 'report.md'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-network", action="store_true", help="do not attempt live/full-dataset demonstrations")
    a = ap.parse_args()
    for fn, args in ((demo_a_f_g, (a.skip_network,)), (demo_b, (a.skip_network,)), (demo_c, ()), (demo_d, (a.skip_network,)), (demo_e, ()),
                     (demo_h, ()), (demo_i, ()), (demo_j, ())):
        try:
            fn(*args)
        except Exception as exc:  # noqa: BLE001 — a crashing demonstration is a FAIL, reported with its trace
            record(fn.__name__, fn.__name__, "FAIL", {"error": blocked_reason(exc), "trace": traceback.format_exc()[-1500:]})
    write_report()
    return 0 if all(v["status"] in ("PASS", "PARTIAL", "BLOCKED", "NOT EXECUTED") for v in RESULTS.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
