"""AETHER-CHG-001 — environmental change detection.

  * Spectral-index differencing with a seasonal guard (before/after must be within ±45 days of the same
    day-of-year, otherwise a seasonal-confounding warning is raised and the result is labelled accordingly).
  * Change Vector Analysis (Malila 1980) magnitude with an Otsu threshold.
  * PCA change (Byrne et al. 1980; Deng et al. 2008): minor components of the bi-temporal stack.
  * Isolation Forest (Liu, Ting & Zhou 2008) on per-pixel difference features — anomaly ranking.
  * Pettitt (1979) non-parametric change-point test for time series.
Every result states that detected change is not necessarily damage and lists confounders (season, sensor,
atmosphere, cloud, misregistration, illumination, resolution).
"""

from __future__ import annotations

import math
from datetime import date
from typing import Any

import numpy as np

from .flood import otsu

ENGINE = {"id": "AETHER-CHG-001", "version": "0.1.0"}
CONFOUNDERS = ["seasonal phenology", "sensor/processing differences", "atmospheric effects", "cloud and cloud shadow",
               "geometric misregistration", "illumination/sun angle", "observation resolution"]
STATEMENT = "Detected change is a statistical departure between observations; it is not by itself evidence of damage."


def seasonal_guard(before: date, after: date, tolerance_days: int = 45) -> dict[str, Any]:
    d = abs((after.timetuple().tm_yday - before.timetuple().tm_yday + 183) % 366 - 183)
    return {"day_of_year_difference": d, "same_season": d <= tolerance_days,
            "warning": None if d <= tolerance_days else f"acquisitions differ by {d} days of year; phenology may dominate the change"}


def _common(a: np.ndarray, b: np.ndarray, mask: np.ndarray | None) -> np.ndarray:
    if a.shape != b.shape:
        raise ValueError("images are not on the same grid; co-register/resample first")
    m = np.isfinite(a) & np.isfinite(b)
    if mask is not None:
        m &= ~mask
    return m


def index_difference(before: np.ndarray, after: np.ndarray, before_date: date, after_date: date, k_sigma: float = 2.0,
                     invalid: np.ndarray | None = None, index_name: str = "NDVI") -> dict[str, Any]:
    m = _common(before, after, invalid)
    if m.mean() < 0.2:
        return {"status": "abstained", "reason": f"only {m.mean():.0%} of pixels are valid in both images (cloud/no data)"}
    d = np.where(m, after - before, np.nan)
    mu, sd = float(np.nanmean(d)), float(np.nanstd(d))
    dec = d < mu - k_sigma * sd
    inc = d > mu + k_sigma * sd
    return {"status": "ok", "engine": ENGINE, "method": f"{index_name} difference, mean ± {k_sigma}σ of the scene difference",
            "difference": d, "decrease": dec, "increase": inc, "valid_fraction": float(m.mean()),
            "decrease_fraction": float(np.nanmean(dec[m])), "increase_fraction": float(np.nanmean(inc[m])),
            "season": seasonal_guard(before_date, after_date), "confounders": CONFOUNDERS, "statement": STATEMENT,
            "uncertainty": "Threshold is relative to the scene distribution (assumes most pixels unchanged); no calibrated probability."}


def cva(before: np.ndarray, after: np.ndarray, invalid: np.ndarray | None = None) -> dict[str, Any]:
    """before/after: (H, W, B) reflectance stacks."""
    if before.shape != after.shape:
        raise ValueError("stacks must share shape")
    diff = after - before
    m = np.all(np.isfinite(diff), -1)
    if invalid is not None:
        m &= ~invalid
    mag = np.where(m, np.sqrt(np.sum(diff ** 2, -1)), np.nan)
    th = otsu(mag, rng=(0.0, float(np.nanpercentile(mag, 99.9)) if np.isfinite(mag).any() else 1.0))
    return {"status": "ok" if th is not None else "abstained", "engine": ENGINE, "magnitude": mag, "threshold": th,
            "change": None if th is None else (mag > th), "direction_deg": np.degrees(np.arctan2(diff[..., -1], diff[..., 0])),
            "statement": STATEMENT, "confounders": CONFOUNDERS}


def pca_change(before: np.ndarray, after: np.ndarray, n_keep: int = 1) -> dict[str, Any]:
    stack = np.concatenate([before, after], -1)
    m = np.all(np.isfinite(stack), -1)
    X = stack[m]
    X = X - X.mean(0)
    _, s, vt = np.linalg.svd(X, full_matrices=False)
    comps = X @ vt.T
    minor = comps[:, -n_keep:]
    out = np.full(before.shape[:2] + (n_keep,), np.nan)
    out[m] = minor
    return {"status": "ok", "engine": ENGINE, "explained_variance": (s ** 2 / np.sum(s ** 2)).tolist(), "minor_components": out,
            "note": "Minor components of the bi-temporal stack often carry change; which component does must be checked visually.",
            "statement": STATEMENT}


def isolation_forest(features: np.ndarray, contamination: float = 0.01, seed: int = 0, max_samples: int = 50_000) -> dict[str, Any]:
    from sklearn.ensemble import IsolationForest
    H, W, F = features.shape
    X = features.reshape(-1, F)
    m = np.all(np.isfinite(X), 1)
    rng = np.random.default_rng(seed)
    fit_idx = np.flatnonzero(m)
    if fit_idx.size > max_samples:
        fit_idx = rng.choice(fit_idx, max_samples, replace=False)
    model = IsolationForest(n_estimators=100, contamination=contamination, random_state=seed).fit(X[fit_idx])
    score = np.full(H * W, np.nan)
    score[m] = -model.score_samples(X[m])
    flag = np.zeros(H * W, bool)
    flag[m] = model.predict(X[m]) == -1
    return {"status": "ok", "engine": ENGINE, "anomaly_score": score.reshape(H, W), "anomalous": flag.reshape(H, W),
            "contamination": contamination, "note": "The contamination fraction fixes the share of pixels flagged; flagged ≠ changed ≠ damaged.",
            "statement": STATEMENT}


def pettitt(series: np.ndarray) -> dict[str, Any]:
    x = np.asarray(series, float)
    x = x[np.isfinite(x)]
    n = x.size
    if n < 10:
        return {"status": "abstained", "reason": "fewer than 10 values"}
    s = np.sign(x[:, None] - x[None, :])
    U = np.array([s[:t + 1, t + 1:].sum() for t in range(n - 1)])
    K = float(np.max(np.abs(U)))
    t = int(np.argmax(np.abs(U)))
    p = min(1.0, 2 * math.exp(-6 * K ** 2 / (n ** 3 + n ** 2)))
    return {"status": "ok", "engine": ENGINE, "change_index": t + 1, "K": K, "p_value_approx": p, "significant_5pct": p < 0.05,
            "note": "Approximate p-value (Pettitt 1979); autocorrelation inflates significance."}
