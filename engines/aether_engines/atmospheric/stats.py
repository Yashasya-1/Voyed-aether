"""Statistics for environmental series. Missing values are counted, never filled."""

from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import date

import numpy as np
from scipy import stats as sps

PERCENTILES = (5, 10, 25, 50, 75, 90, 95, 99)


def _arr(values: Sequence[float | None]) -> tuple[np.ndarray, int]:
    a = np.array([np.nan if v is None else float(v) for v in values], dtype=float)
    return a, int(np.isnan(a).sum())


def describe(values: Sequence[float | None]) -> dict:
    a, missing = _arr(values)
    n = len(a)
    v = a[~np.isnan(a)]
    out = {"n": n, "n_valid": int(v.size), "n_missing": missing, "missing_pct": round(100 * missing / n, 2) if n else None}
    if v.size == 0:
        return out | {k: None for k in ("min", "max", "mean", "median", "std")} | {"percentiles": {}}
    return out | {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "median": float(np.median(v)),
                  "std": float(v.std(ddof=1)) if v.size > 1 else None,
                  "percentiles": {f"p{p}": float(np.percentile(v, p)) for p in PERCENTILES}}


def trend(times: Sequence[date], values: Sequence[float | None], per: str = "decade") -> dict:
    """Theil–Sen slope with 95% interval and a Mann–Kendall-type significance (Kendall's tau vs time)."""
    pairs = [(t, v) for t, v in zip(times, values, strict=True) if v is not None and math.isfinite(v)]
    if len(pairs) < 10:
        return {"status": "insufficient_data", "n": len(pairs), "required": 10}
    x = np.array([t.toordinal() for t, _ in pairs], dtype=float) / 365.25
    y = np.array([v for _, v in pairs])
    slope, intercept, lo, hi = sps.theilslopes(y, x, 0.95)
    tau, p = sps.kendalltau(x, y)
    k = 10.0 if per == "decade" else 1.0
    return {"status": "ok", "n": len(pairs), "method": "Theil–Sen estimator; Kendall tau test (no autocorrelation correction)",
            f"slope_per_{per}": float(slope * k), "slope_ci95": [float(lo * k), float(hi * k)], "kendall_tau": float(tau), "p_value": float(p),
            "significant_at_0.05": bool(p < 0.05)}


def seasonal_reference(history: Sequence[tuple[date, float | None]], target: date, window_days: int = 7,
                       exclude_years: set[int] | None = None) -> np.ndarray:
    """All reference values within ±window_days of target's day-of-year (calendar-day distance, wraps at year end),
    excluding the given years. Accounts for the seasonal cycle when computing anomalies."""
    excl = exclude_years or set()
    tdoy = target.timetuple().tm_yday
    out = []
    for d, v in history:
        if v is None or d.year in excl:
            continue
        diff = abs(d.timetuple().tm_yday - tdoy)
        if min(diff, 365 - diff) <= window_days:
            out.append(v)
    return np.array(out, dtype=float)


def standardized_anomaly(value: float, ref: np.ndarray) -> float | None:
    if ref.size < 30 or ref.std(ddof=1) == 0:
        return None
    return float((value - ref.mean()) / ref.std(ddof=1))


def robust_z(value: float, ref: np.ndarray) -> float | None:
    if ref.size < 30:
        return None
    med = np.median(ref)
    mad = np.median(np.abs(ref - med)) * 1.4826
    return None if mad == 0 else float((value - med) / mad)


def percentile_rank(value: float, ref: np.ndarray) -> float | None:
    if ref.size < 30:
        return None
    return float(sps.percentileofscore(ref, value, kind="weak"))


def reference_years(history: Sequence[tuple[date, float | None]], exclude_years: set[int] | None = None) -> int:
    return len({d.year for d, v in history if v is not None and d.year not in (exclude_years or set())})
