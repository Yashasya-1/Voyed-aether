"""AETHER-FLD-002 — static flood-susceptibility screening and forecast flood-hazard context.

Five things are kept strictly apart (each output states which one it is):
  observed_inundation      satellite detection (AETHER-FLD-001)
  static_susceptibility    terrain-based screening (this module: HAND, TWI) — time-invariant, NOT a forecast
  forecast_hazard_context  external hydrological forecasts (GloFAS via Open-Meteo) and precipitation forecasts
  hydrological_simulation  NOT implemented (no calibrated rainfall–runoff or hydraulic model)
  infrastructure_exposure  hazard_exposure module

Methods
  * Depression filling: priority-flood with ε-gradient (Barnes, Lehman & Mulla 2014, *Computers & Geosciences* 62).
  * D8 flow directions (O'Callaghan & Mark 1984), flow accumulation in topological (elevation) order.
  * HAND — Height Above Nearest Drainage (Rennó et al. 2008; Nobre et al. 2011).
  * TWI = ln(a / tan β) (Beven & Kirkby 1979), a = specific catchment area.
"""

from __future__ import annotations

import heapq
import math
from typing import Any

import numpy as np

from ..geospatial.geo001 import slope_horn

ENGINE = {"id": "AETHER-FLD-002", "version": "0.1.0"}
MAX_CELLS = 1_000_000
# D8 neighbour offsets (row, col) and distance multipliers
D8 = [(-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1)]
HAND_CLASS_BREAKS_M = (5.0, 15.0)
CATEGORY = {"observed_inundation": "AETHER-FLD-001", "static_susceptibility": "AETHER-FLD-002 terrain screening",
            "forecast_hazard_context": "external hydrological/meteorological forecasts", "hydrological_simulation": "not implemented",
            "infrastructure_exposure": "AETHER-EXP-H01"}


def fill_depressions(dem: np.ndarray, eps: float = 1e-4) -> np.ndarray:
    """Priority-flood + ε. NaN cells are treated as outlets (edges of valid data drain)."""
    h, w = dem.shape
    if h * w > MAX_CELLS:
        raise ValueError(f"DEM too large for in-process filling ({h * w} > {MAX_CELLS} cells)")
    z = dem.astype(np.float64).copy()
    nan = ~np.isfinite(z)
    closed = nan.copy()
    pq: list[tuple[float, int, int]] = []
    for r in range(h):
        for c in range(w):
            if closed[r, c]:
                continue
            edge = r in (0, h - 1) or c in (0, w - 1)
            if not edge:
                for dr, dc in D8:
                    if nan[r + dr, c + dc]:
                        edge = True
                        break
            if edge:
                heapq.heappush(pq, (z[r, c], r, c))
                closed[r, c] = True
    while pq:
        zc, r, c = heapq.heappop(pq)
        for dr, dc in D8:
            rr, cc = r + dr, c + dc
            if 0 <= rr < h and 0 <= cc < w and not closed[rr, cc]:
                closed[rr, cc] = True
                if z[rr, cc] <= zc:
                    z[rr, cc] = zc + eps
                heapq.heappush(pq, (z[rr, cc], rr, cc))
    z[nan] = np.nan
    return z


def d8_receivers(z: np.ndarray, dx: float, dy: float) -> np.ndarray:
    """Flat index of the steepest-descent neighbour; −1 for outlets/sinks/no-data."""
    h, w = z.shape
    best = np.zeros((h, w))
    rec = np.full((h, w), -1, np.int64)
    zp = np.pad(z, 1, constant_values=np.nan)
    idx = np.arange(h * w).reshape(h, w)
    for dr, dc in D8:
        dist = math.hypot(dr * dy, dc * dx)
        nb = zp[1 + dr:1 + dr + h, 1 + dc:1 + dc + w]
        with np.errstate(invalid="ignore"):
            slope = (z - nb) / dist
        better = np.isfinite(slope) & (slope > best)
        rr = np.clip(np.arange(h)[:, None] + dr, 0, h - 1)
        cc = np.clip(np.arange(w)[None, :] + dc, 0, w - 1)
        rec = np.where(better, idx[rr, cc], rec)
        best = np.where(better, slope, best)
    rec[~np.isfinite(z)] = -1
    return rec


def flow_accumulation(z: np.ndarray, rec: np.ndarray) -> np.ndarray:
    """Number of cells draining through each cell (including itself)."""
    flat = z.ravel()
    order = np.argsort(np.where(np.isfinite(flat), -flat, np.inf), kind="stable")
    acc = np.where(np.isfinite(flat), 1.0, 0.0)
    r = rec.ravel()
    for i in order:
        if not np.isfinite(flat[i]):
            continue
        j = r[i]
        if j >= 0:
            acc[j] += acc[i]
    return acc.reshape(z.shape)


def hand(z: np.ndarray, rec: np.ndarray, streams: np.ndarray, dem: np.ndarray | None = None) -> np.ndarray:
    """HAND = elevation − elevation of the drainage cell reached by following D8 directions downstream.
    Uses the *original* DEM elevations when supplied (filling only defines the flow paths)."""
    zz = (dem if dem is not None else z).ravel()
    flat = z.ravel()
    order = np.argsort(np.where(np.isfinite(flat), flat, np.inf), kind="stable")   # ascending: receivers first
    drain = np.full(flat.shape, np.nan)
    s, r = streams.ravel(), rec.ravel()
    for i in order:
        if not np.isfinite(flat[i]):
            continue
        if s[i]:
            drain[i] = zz[i]
        elif r[i] >= 0 and np.isfinite(drain[r[i]]):
            drain[i] = drain[r[i]]
    return (zz - drain).reshape(z.shape)


def analyse_dem(dem: np.ndarray, dx_m: float, dy_m: float, stream_threshold_km2: float = 1.0) -> dict[str, Any]:
    if dem.size > MAX_CELLS:
        raise ValueError("DEM exceeds the processing limit")
    filled = fill_depressions(dem)
    rec = d8_receivers(filled, dx_m, dy_m)
    acc = flow_accumulation(filled, rec)
    cell_area = dx_m * dy_m
    thr_cells = max(1, int(round(stream_threshold_km2 * 1e6 / cell_area)))
    streams = acc >= thr_cells
    hnd = hand(filled, rec, streams, dem)
    slope_deg = slope_horn(np.where(np.isfinite(dem), dem, np.nanmean(dem)), dx_m, dy_m)
    tanb = np.maximum(np.tan(np.radians(slope_deg)), 1e-3)
    sca = acc * cell_area / math.sqrt(dx_m * dy_m)
    twi = np.log(sca / tanb)
    twi[~np.isfinite(dem)] = np.nan
    lo, hi = HAND_CLASS_BREAKS_M
    cls = np.full(dem.shape, 0, np.uint8)
    cls[(hnd <= lo)] = 3
    cls[(hnd > lo) & (hnd <= hi)] = 2
    cls[hnd > hi] = 1
    cls[~np.isfinite(hnd)] = 0
    return {"engine": ENGINE, "category": "static_susceptibility", "filled": filled, "receivers": rec, "accumulation_cells": acc,
            "streams": streams, "hand_m": hnd, "twi": twi, "slope_deg": slope_deg, "screening_class": cls,
            "screening_legend": {0: "no data / not connected to drainage", 1: f"low (HAND > {hi:g} m)", 2: f"moderate ({lo:g}–{hi:g} m)", 3: f"high (HAND ≤ {lo:g} m)"},
            "stream_threshold_km2": stream_threshold_km2, "fill_changed_cells": int(np.sum(np.abs(filled - dem) > 1e-6)),
            "interpretation": ("Terrain-based relative susceptibility: low height above the nearest drainage line means water reaching "
                               "the channel can more easily reach the location. It is static (no rainfall, no river state, no defences) "
                               "and is not a flood forecast or a probability."),
            "limitations": ["DEM vertical error (Copernicus GLO-30 ≈ <4 m LE90 globally) is comparable to the class breaks.",
                            "Flood defences, culverts and channels narrower than the DEM resolution are not represented.",
                            "Stream network depends on the accumulation threshold; HAND changes with it.",
                            "Class breaks (5 m, 15 m) are screening conventions, not calibrated against observed floods."]}


def discharge_context(member_forecasts: dict[str, list[float]], climatology: list[float]) -> dict[str, Any]:
    """Forecast river discharge (ensemble members per valid day) against the same model's reanalysis climatology
    at that river pixel. Output is the forecast's position within the model climate — not a flood probability."""
    clim = np.asarray([c for c in climatology if c is not None and np.isfinite(c)], float)
    if clim.size < 365 * 10:
        return {"status": "abstained", "category": "forecast_hazard_context", "reason": f"climatology has {clim.size} daily values; ≥ 10 years required"}
    p95, p99 = np.percentile(clim, [95, 99])
    days = []
    for day, mem in sorted(member_forecasts.items()):
        m = np.asarray([x for x in mem if x is not None], float)
        if m.size == 0:
            continue
        med = float(np.median(m))
        days.append({"date": day, "members": int(m.size), "median_m3s": round(med, 2), "median_percentile_of_climate": round(float((clim < med).mean() * 100), 1),
                     "member_fraction_above_p95": round(float((m > p95).mean()), 3), "member_fraction_above_p99": round(float((m > p99).mean()), 3)})
    return {"status": "ok", "category": "forecast_hazard_context", "climatology_years": round(clim.size / 365.25, 1),
            "climate_p95_m3s": round(float(p95), 2), "climate_p99_m3s": round(float(p99), 2), "days": days,
            "labels": {"member_fraction": "uncalibrated ensemble relative frequency — not a probability"},
            "source_note": "GloFAS (Copernicus Emergency Management Service) via Open-Meteo Flood API; Voyed does not run a hydrological model. River pixel ≈5 km; small catchments are not resolved."}
