"""AETHER-FIR-001 — wildfire environmental intelligence.

* Clustering of satellite thermal-anomaly detections (NASA FIRMS VIIRS/MODIS) with DBSCAN on great-circle
  distance (Ester et al. 1996), followed by day-to-day event tracking.
* Proximity of detections/clusters to registered assets (AETHER-GEO-001 geodesics).
* Canadian Forest Fire Weather Index (FWI) System (Van Wagner 1987, Canadian Forestry Service Forestry
  Technical Report 35), with the latitude-dependent day-length factors used by the CFS ``cffdrs`` package
  (Lawson & Armitage 2008). Equations and day-length tables were cross-checked line by line against the
  CFS ``cffdrs_py`` source (read, not executed: GPL-2 code is not distributed or run here).

Terminology (never mixed): a FIRMS point is a *satellite thermal detection* (may be a fire, flare, hot
industrial surface or volcano); a *confirmed wildfire* requires an authority/ground report (not ingested);
*fire-weather danger* is a meteorological index, not a probability of ignition or a spread prediction.
FWI was developed for Canadian conifer fuels; its interpretation for Indian forest/grassland fuels is not
validated here.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date, datetime, timedelta
from typing import Any

import numpy as np

ENGINE = {"id": "AETHER-FIR-001", "version": "0.1.0"}
EARTH_R_M = 6_371_008.8
STARTUP = {"ffmc": 85.0, "dmc": 6.0, "dc": 15.0}
DMC_DAYLENGTH = {
    "n_gt30": [6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0],
    "n_10_30": [7.9, 8.4, 8.9, 9.5, 9.9, 10.2, 10.1, 9.7, 9.1, 8.6, 8.1, 7.8],
    "s_10_30": [10.1, 9.6, 9.1, 8.5, 8.1, 7.8, 7.9, 8.3, 8.9, 9.4, 9.9, 10.2],
    "s_gt30": [11.5, 10.5, 9.2, 7.9, 6.8, 6.2, 6.5, 7.4, 8.7, 10.0, 11.2, 11.8],
}
DC_DAYLENGTH = {"n_gt20": [-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, -1.6, -1.6],
                "s_gt20": [6.4, 5.0, 2.4, 0.4, -1.6, -1.6, -1.6, -1.6, -1.6, 0.9, 3.8, 5.8]}


# ----------------------------------------------------------------------------- FWI system
def ffmc(ffmc_yda: float, temp: float, rh: float, ws_kmh: float, rain: float) -> float:
    mo = 147.2 * (101.0 - ffmc_yda) / (59.5 + ffmc_yda)
    if rain > 0.5:
        rf = rain - 0.5
        inc = 42.5 * rf * math.exp(-100.0 / (251.0 - mo)) * (1.0 - math.exp(-6.93 / rf))
        mo = mo + inc + (0.0015 * (mo - 150.0) ** 2 * math.sqrt(rf) if mo > 150.0 else 0.0)
        mo = min(mo, 250.0)
    ed = 0.942 * rh ** 0.679 + 11.0 * math.exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temp) * (1.0 - math.exp(-0.115 * rh))
    if mo > ed:
        ko = 0.424 * (1.0 - (rh / 100.0) ** 1.7) + 0.0694 * math.sqrt(ws_kmh) * (1.0 - (rh / 100.0) ** 8)
        kd = ko * 0.581 * math.exp(0.0365 * temp)
        m = ed + (mo - ed) * 10.0 ** (-kd)
    else:
        ew = 0.618 * rh ** 0.753 + 10.0 * math.exp((rh - 100.0) / 10.0) + 0.18 * (21.1 - temp) * (1.0 - math.exp(-0.115 * rh))
        if mo < ew:
            k1 = 0.424 * (1.0 - ((100.0 - rh) / 100.0) ** 1.7) + 0.0694 * math.sqrt(ws_kmh) * (1.0 - ((100.0 - rh) / 100.0) ** 8)
            kw = k1 * 0.581 * math.exp(0.0365 * temp)
            m = ew - (ew - mo) * 10.0 ** (-kw)
        else:
            m = mo
    return min(max(59.5 * (250.0 - m) / (147.2 + m), 0.0), 101.0)


def _dmc_el(lat: float, month: int) -> float:
    if lat > 30:
        return DMC_DAYLENGTH["n_gt30"][month - 1]
    if lat > 10:
        return DMC_DAYLENGTH["n_10_30"][month - 1]
    if lat > -10:
        return 9.0
    if lat > -30:
        return DMC_DAYLENGTH["s_10_30"][month - 1]
    return DMC_DAYLENGTH["s_gt30"][month - 1]


def _dc_fl(lat: float, month: int) -> float:
    if lat > 20:
        return DC_DAYLENGTH["n_gt20"][month - 1]
    if lat > -20:
        return 1.4
    return DC_DAYLENGTH["s_gt20"][month - 1]


def dmc(dmc_yda: float, temp: float, rh: float, rain: float, lat: float, month: int) -> float:
    t = max(temp, -1.1)
    rk = 1.894 * (t + 1.1) * (100.0 - rh) * _dmc_el(lat, month) * 1e-4
    if rain > 1.5:
        re = 0.92 * rain - 1.27
        mo = 20.0 + 280.0 / math.exp(0.023 * dmc_yda)   # as in the CFS cffdrs code (VW 1987 eq. 12: 20 + exp(5.6348 − P/43.43))
        if dmc_yda <= 33:
            b = 100.0 / (0.5 + 0.3 * dmc_yda)
        elif dmc_yda <= 65:
            b = 14.0 - 1.3 * math.log(dmc_yda)
        else:
            b = 6.2 * math.log(dmc_yda) - 17.2
        mr = mo + 1000.0 * re / (48.77 + b * re)
        pr = max(43.43 * (5.6348 - math.log(mr - 20.0)), 0.0)
    else:
        pr = dmc_yda
    return max(pr + rk, 0.0)


def dc(dc_yda: float, temp: float, rain: float, lat: float, month: int) -> float:
    t = max(temp, -2.8)
    pe = max((0.36 * (t + 2.8) + _dc_fl(lat, month)) / 2.0, 0.0)
    if rain > 2.8:
        rd = 0.83 * rain - 1.27
        qo = 800.0 * math.exp(-dc_yda / 400.0)
        qr = qo + 3.937 * rd
        dr = max(400.0 * math.log(800.0 / qr), 0.0)
    else:
        dr = dc_yda
    return max(dr + pe, 0.0)


def isi(ffmc_v: float, ws_kmh: float) -> float:
    fm = 147.2 * (101.0 - ffmc_v) / (59.5 + ffmc_v)
    sf = 19.115 * math.exp(-0.1386 * fm) * (1.0 + fm ** 5.31 / 4.93e7)
    return sf * math.exp(0.05039 * ws_kmh)   # 19.115 = 0.208 × 91.9 (VW 1987 eqs 24–26)


def bui(dmc_v: float, dc_v: float) -> float:
    if dmc_v == 0 and dc_v == 0:
        return 0.0
    if dmc_v <= 0.4 * dc_v:
        b = 0.8 * dc_v * dmc_v / (dmc_v + 0.4 * dc_v)
    else:
        b = dmc_v - (1.0 - 0.8 * dc_v / (dmc_v + 0.4 * dc_v)) * (0.92 + (0.0114 * dmc_v) ** 1.7)
    return max(b, 0.0)


def fwi(isi_v: float, bui_v: float) -> float:
    bb = 0.1 * isi_v * (0.626 * bui_v ** 0.809 + 2.0) if bui_v <= 80 else 0.1 * isi_v * (1000.0 / (25.0 + 108.64 * math.exp(-0.023 * bui_v)))
    return bb if bb <= 1.0 else math.exp(2.72 * (0.434 * math.log(bb)) ** 0.647)


def fwi_series(days: Sequence[dict[str, Any]], lat: float, start: dict[str, float] | None = None) -> dict[str, Any]:
    """days: [{date, temp (°C, local noon), rh (%), ws (km/h, 10 m), rain (mm, 24 h to noon)}]. Gaps stop the chain
    (codes must be restarted), they are never interpolated."""
    s = {**STARTUP, **(start or {})}
    out, prev_date = [], None
    for d in days:
        dd = d["date"] if isinstance(d["date"], date) else date.fromisoformat(d["date"])
        if any(d.get(k) is None for k in ("temp", "rh", "ws", "rain")) or (prev_date and dd - prev_date != timedelta(days=1)):
            out.append({"date": dd.isoformat(), "status": "chain_broken", "reason": "missing input or date gap; codes restart from start-up values"})
            s = {**STARTUP, **(start or {})}
            prev_date = dd if all(d.get(k) is not None for k in ("temp", "rh", "ws", "rain")) else None
            continue
        rh = min(max(d["rh"], 0.0), 100.0)
        f = ffmc(s["ffmc"], d["temp"], rh, d["ws"], d["rain"])
        m = dmc(s["dmc"], d["temp"], rh, d["rain"], lat, dd.month)
        c = dc(s["dc"], d["temp"], d["rain"], lat, dd.month)
        i = isi(f, d["ws"])
        b = bui(m, c)
        w = fwi(i, b)
        out.append({"date": dd.isoformat(), "status": "ok", "ffmc": round(f, 2), "dmc": round(m, 2), "dc": round(c, 2), "isi": round(i, 2),
                    "bui": round(b, 2), "fwi": round(w, 2), "dsr": round(0.0272 * w ** 1.77, 3)})
        s, prev_date = {"ffmc": f, "dmc": m, "dc": c}, dd
    return {"engine": ENGINE, "system": "Canadian FWI System (Van Wagner 1987)", "latitude": lat, "days": out,
            "interpretation": "Fire-weather danger indices from weather only (no fuel, ignition or spread). Not a probability.",
            "limitations": ["Inputs should be local-noon observations; model or daily-mean inputs bias the codes.",
                            "Danger-class boundaries are region-specific and are not defined here for Indian fuels.",
                            "Start-up values assume a snow-free spring start; a few weeks of spin-up are needed before DMC/DC are meaningful."]}


# ----------------------------------------------------------------------------- detections
def cluster_detections(dets: Sequence[dict[str, Any]], eps_m: float = 750.0, min_samples: int = 1, max_hours: float = 24.0) -> list[dict[str, Any]]:
    """dets: [{latitude, longitude, time (datetime), frp (MW, optional), confidence, satellite}].
    Detections are grouped within time windows of ``max_hours`` and spatial ε (default 750 m ≈ 2× VIIRS pixel)."""
    from sklearn.cluster import DBSCAN
    if not dets:
        return []
    dets = sorted(dets, key=lambda d: d["time"])
    windows: list[list[dict]] = []
    for d in dets:
        if windows and (d["time"] - windows[-1][0]["time"]).total_seconds() <= max_hours * 3600:
            windows[-1].append(d)
        else:
            windows.append([d])
    clusters = []
    for w in windows:
        X = np.radians([[d["latitude"], d["longitude"]] for d in w])
        lab = DBSCAN(eps=eps_m / EARTH_R_M, min_samples=min_samples, metric="haversine", algorithm="ball_tree").fit(X).labels_
        for k in sorted(set(lab)):
            members = [w[i] for i in np.flatnonzero(lab == k)]
            frp = [m.get("frp") for m in members if m.get("frp") is not None]
            lats, lons = [m["latitude"] for m in members], [m["longitude"] for m in members]
            clusters.append({"n_detections": len(members), "centroid": [float(np.mean(lons)), float(np.mean(lats))],
                             "bbox": [min(lons), min(lats), max(lons), max(lats)], "first": min(m["time"] for m in members).isoformat(),
                             "last": max(m["time"] for m in members).isoformat(), "frp_sum_mw": round(sum(frp), 1) if frp else None,
                             "frp_max_mw": max(frp) if frp else None, "satellites": sorted({m.get("satellite", "?") for m in members}),
                             "kind": "satellite thermal-anomaly cluster (not a confirmed wildfire)"})
    return clusters


def haversine_m(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_R_M * math.asin(math.sqrt(a))


def track_events(clusters: Sequence[dict[str, Any]], link_m: float = 2_000.0, max_gap_h: float = 36.0) -> list[dict[str, Any]]:
    """Link clusters across time windows into events (nearest previous cluster within link distance and gap)."""
    events: list[dict[str, Any]] = []
    for c in sorted(clusters, key=lambda c: c["first"]):
        t = datetime.fromisoformat(c["first"])
        best, best_d = None, None
        for e in events:
            gap = (t - datetime.fromisoformat(e["last"])).total_seconds() / 3600
            if 0 <= gap <= max_gap_h:
                d = haversine_m(*c["centroid"], *e["centroids"][-1])
                if d <= link_m and (best_d is None or d < best_d):
                    best, best_d = e, d
        if best is None:
            events.append({"event_id": f"FIR-{len(events) + 1:04d}", "first": c["first"], "last": c["last"], "centroids": [c["centroid"]],
                           "n_clusters": 1, "n_detections": c["n_detections"], "frp_max_mw": c["frp_max_mw"]})
        else:
            best["last"] = max(best["last"], c["last"])
            best["centroids"].append(c["centroid"])
            best["n_clusters"] += 1
            best["n_detections"] += c["n_detections"]
            best["frp_max_mw"] = max(x for x in (best["frp_max_mw"], c["frp_max_mw"]) if x is not None) if (best["frp_max_mw"] or c["frp_max_mw"]) else None
    for e in events:
        e["duration_h"] = round((datetime.fromisoformat(e["last"]) - datetime.fromisoformat(e["first"])).total_seconds() / 3600, 1)
        e["kind"] = "tracked thermal-anomaly event (not a confirmed wildfire)"
    return events
