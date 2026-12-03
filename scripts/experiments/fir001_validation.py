#!/usr/bin/env python
"""AETHER-FIR-001 wildfire validation: thermal-anomaly clustering and event tracking vs the MODIS burned-area product.

Inputs (anonymous Microsoft Planetary Computer, no FIRMS key needed)
  Active fire: MODIS MOD14A1/MYD14A1 v6.1 daily FireMask (1 km), classes 7–9 (low/nominal/high-confidence fire).
  Reference:   MODIS MCD64A1 v6.1 monthly burned area (500 m, Burn_Date = day of year).

Question answered
  Do the engine's clusters/events correspond to land that the burned-area product later maps as burned (a proxy
  for "confirmed fire activity"), and what share of mapped burned patches does the engine see?

Independence (read before quoting any number)
  MCD64A1 uses MODIS active-fire observations inside its algorithm (Giglio et al. 2018), so agreement between the
  two is partly by construction. Results here measure CONSISTENCY of the engine's clustering/tracking with an
  established product family, not independent wildfire-detection accuracy. Thermal anomalies include agricultural
  burning and industrial heat sources; burned area misses small and understorey fires. Distances used for asset
  exposure are additionally checked against pyproj geodesics.

Usage: python scripts/experiments/fir001_validation.py [--bbox W S E N] [--start 2024-04-01 --end 2024-05-31]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engines"), str(Path(__file__).parent)]

import _plots as plots  # noqa: E402
from aether_engines.earth_ai import wildfire as fir  # noqa: E402
from aether_engines.earth_ai.experiments import Experiment, peak_rss_mb  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402
from rasterio.transform import from_origin  # noqa: E402

UTTARAKHAND = (77.5, 28.7, 81.1, 31.5)
FIRE_CLASSES = (7, 8, 9)
FIRE_RES, BA_RES = 0.01, 0.005           # ≈ 1 km and ≈ 500 m in degrees
MATCH_M = 1500.0
DATE_WINDOW = (-8, 16)                    # burn date may precede/follow first detection (MCD64A1 date uncertainty)


def grid(bbox, res):
    w, s, e, n = bbox
    return from_origin(w, n, res, res), (int(round((n - s) / res)), int(round((e - w) / res)))


def active_fires(bbox, start: date, end: date, exp: Experiment) -> list[dict]:
    tr, shape = grid(bbox, FIRE_RES)
    dets = []
    for coll in ("modis-14A1-061",):
        items = rd.pc_search(coll, bbox, f"{start}T00:00:00Z", f"{end}T23:59:59Z", limit=200)
        exp.log(f"{coll}: {len(items)} items")
        for it in items:
            asset = it["assets"].get("FireMask")
            if not asset:
                continue
            href = rd.pc_signed(asset["href"], coll)
            t0 = datetime.fromisoformat((it["properties"].get("start_datetime") or it["properties"]["datetime"]).replace("Z", "+00:00"))
            sat = "Terra" if "MOD14" in it["id"] else "Aqua" if "MYD14" in it["id"] else "MODIS"
            for b in range(1, rd.band_count(href) + 1):
                day = (t0 + timedelta(days=b - 1)).date()
                if not (start <= day <= end):
                    continue
                fm = rd.read_onto_grid(href, tr, shape, resampling="nearest", band=b)
                rr, cc = np.nonzero(np.isin(np.nan_to_num(fm, nan=0).astype(int), FIRE_CLASSES))
                for r, c in zip(rr, cc, strict=True):
                    lon, lat = tr * (c + 0.5, r + 0.5)
                    dets.append({"latitude": float(lat), "longitude": float(lon), "time": datetime(day.year, day.month, day.day, 12, tzinfo=UTC),
                                 "confidence": int(fm[r, c]), "satellite": sat})
    return dets


def burned_area(bbox, start: date, end: date, exp: Experiment):
    tr, shape = grid(bbox, BA_RES)
    burn = np.full(shape, np.nan, np.float32)            # ordinal day (date.toordinal) of burn, NaN = not burned
    items = rd.pc_search("modis-64A1-061", bbox, f"{start - timedelta(days=31)}T00:00:00Z", f"{end + timedelta(days=31)}T23:59:59Z", limit=100)
    exp.log(f"modis-64A1-061: {len(items)} items")
    for it in items:
        asset = it["assets"].get("Burn_Date")
        if not asset:
            continue
        doy = rd.read_onto_grid(rd.pc_signed(asset["href"], "modis-64A1-061"), tr, shape, resampling="nearest")
        year = int((it["properties"].get("start_datetime") or it["properties"]["datetime"])[:4])
        m = np.isfinite(doy) & (doy >= 1) & (doy <= 366)
        ordv = np.where(m, date(year, 1, 1).toordinal() - 1 + np.nan_to_num(doy, nan=0), np.nan)
        burn = np.where(np.isfinite(burn), burn, ordv).astype(np.float32)
    in_period = np.isfinite(burn) & (burn >= (start + timedelta(days=DATE_WINDOW[0])).toordinal()) & (burn <= (end + timedelta(days=DATE_WINDOW[1])).toordinal())
    return np.where(in_period, burn, np.nan), tr


def hav(lon0: float, lat0: float, lons: np.ndarray, lats: np.ndarray) -> np.ndarray:
    """Vectorised form of wildfire.haversine_m (same sphere radius); equality is unit-tested."""
    p1, p2 = np.radians(lat0), np.radians(lats)
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(np.radians(lons - lon0) / 2) ** 2
    return 2 * fir.EARTH_R_M * np.arcsin(np.sqrt(a))


def match(clusters: list[dict], burn: np.ndarray, tr) -> tuple[list[bool], dict]:
    from scipy.ndimage import label
    rows, cols = np.nonzero(np.isfinite(burn))
    lon, lat = tr * (cols + 0.5, rows + 0.5)
    bdate = burn[rows, cols]
    confirmed = []
    for c in clusters:
        first = datetime.fromisoformat(c["first"]).date().toordinal()
        cx, cy = c["centroid"]
        near = np.abs(lat - cy) < 0.05
        ok = False
        if near.any():
            d = hav(cx, cy, lon[near], lat[near])
            dd = bdate[near] - first
            ok = bool(np.any((d <= MATCH_M) & (dd >= DATE_WINDOW[0]) & (dd <= DATE_WINDOW[1])))
        confirmed.append(ok)
    lab, n = label(np.isfinite(burn), structure=np.ones((3, 3)))
    cents = np.array([c["centroid"] for c in clusters]) if clusters else np.zeros((0, 2))
    px_km2 = (BA_RES * 111.32) ** 2 * np.cos(np.deg2rad(np.mean([tr.f, tr.f + tr.e * burn.shape[0]])))
    patches = {"n": int(n), "by_size": {}}
    bins = {"<1 km²": (0, 1), "1–5 km²": (1, 5), ">5 km²": (5, 1e9)}
    hits = {k: [0, 0] for k in bins}
    for k in range(1, n + 1):
        r, c = np.nonzero(lab == k)
        area = len(r) * px_km2
        b = next(name for name, (lo, hi) in bins.items() if lo <= area < hi)
        hits[b][1] += 1
        plon, plat = tr * (c + 0.5, r + 0.5)
        if len(cents):
            near = (np.abs(cents[:, 1][:, None] - plat[None, :]) < 0.03).any(axis=1)
            seen = any(hav(cx, cy, plon, plat).min() <= MATCH_M for cx, cy in cents[near])
            hits[b][0] += int(seen)
    patches["by_size"] = {k: {"patches": v[1], "seen_by_engine": v[0], "fraction": v[0] / v[1] if v[1] else None} for k, v in hits.items()}
    return confirmed, patches


def distance_check(n: int = 2000, seed: int = 0) -> dict:
    from pyproj import Geod
    g = Geod(ellps="WGS84")
    rng = np.random.default_rng(seed)
    lon1, lat1 = rng.uniform(68, 97, n), rng.uniform(8, 35, n)
    az, dist = rng.uniform(0, 360, n), rng.uniform(100, 50_000, n)
    lon2, lat2, _ = g.fwd(lon1, lat1, az, dist)
    h = np.array([fir.haversine_m(a, b, c, d) for a, b, c, d in zip(lon1, lat1, lon2, lat2, strict=True)])
    rel = np.abs(h - dist) / dist
    return {"pairs": n, "max_relative_error": float(rel.max()), "median_relative_error": float(np.median(rel)),
            "note": "spherical haversine vs WGS84 geodesic (pyproj); up to ≈ 0.55 % expected from the Earth's flattening"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--bbox", nargs=4, type=float, default=list(UTTARAKHAND))
    ap.add_argument("--start", default="2024-04-01")
    ap.add_argument("--end", default="2024-05-31")
    ap.add_argument("--eps-m", type=float, default=1500.0)
    a = ap.parse_args()
    start, end, bbox = date.fromisoformat(a.start), date.fromisoformat(a.end), tuple(a.bbox)
    exp = Experiment(a.out, "fir001_validation", {"bbox": bbox, "start": a.start, "end": a.end, "eps_m": a.eps_m, "match_m": MATCH_M,
                                                  "date_window_days": DATE_WINDOW, "engine": fir.ENGINE,
                                                  "inputs": "MODIS MOD14A1/MYD14A1 v6.1 FireMask (Planetary Computer)", "reference": "MODIS MCD64A1 v6.1 Burn_Date"}, 0)
    out: dict = {"distance_check": distance_check()}
    try:
        with exp.stage("active_fire"):
            dets = active_fires(bbox, start, end, exp)
        with exp.stage("cluster_track"):
            clusters = fir.cluster_detections(dets, eps_m=a.eps_m, max_hours=24)
            events = fir.track_events(clusters, link_m=2 * a.eps_m, max_gap_h=48)
        with exp.stage("burned_area"):
            burn, tr = burned_area(bbox, start, end, exp)
        with exp.stage("match"):
            conf, patches = match(clusters, burn, tr)
    except Exception as exc:
        exp.record("error", f"{type(exc).__name__}: {exc}")
        exp.record("results", out)
        exp.finish()
        print(f"BLOCKED: {type(exc).__name__}: {exc}")
        raise SystemExit(2) from exc
    ev_conf = []
    for e in events:
        ev_conf.append(any(cf for c, cf in zip(clusters, conf, strict=True) if c["centroid"] in e["centroids"]))
    out.update({"detections": len(dets), "clusters": len(clusters), "events": len(events),
                "clusters_confirmed_by_burned_area": int(sum(conf)), "cluster_confirmation_fraction": float(np.mean(conf)) if conf else None,
                "events_confirmed": int(sum(ev_conf)), "event_confirmation_fraction": float(np.mean(ev_conf)) if ev_conf else None,
                "burned_pixels": int(np.isfinite(burn).sum()), "burned_patches": patches,
                "events_by_duration_h": {k: int(sum(1 for e in events if lo <= e["duration_h"] < hi)) for k, (lo, hi) in
                                         {"<24 h": (0, 24), "24–72 h": (24, 72), "≥72 h": (72, 1e9)}.items()}})
    exp.record("results", out)
    with exp.stage("figures"):
        days = sorted({d["time"].date() for d in dets})
        plots.line([str(d)[5:] for d in days], {"detections": [sum(1 for x in dets if x["time"].date() == d) for d in days]},
                   "date", "MODIS fire pixels", "Daily MODIS active-fire pixels in the study box", exp.dir / "plots" / "fir001_daily_detections.png")
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    exp.finish()
    print(json.dumps({"run": str(exp.dir), **{k: out[k] for k in ("detections", "clusters", "events", "cluster_confirmation_fraction")}}, indent=1, default=str))


if __name__ == "__main__":
    main()
