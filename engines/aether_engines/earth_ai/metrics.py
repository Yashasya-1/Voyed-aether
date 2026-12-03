"""Verification metrics for Phase 4 (categorical, continuous, probabilistic).

Definitions follow Wilks (2019) *Statistical Methods in the Atmospheric Sciences* (4th ed.), ch. 9, and
the WMO/WWRP Joint Working Group on Forecast Verification Research conventions:

* POD (hit rate / recall) = a / (a + c)
* FAR (false alarm **ratio**) = b / (a + b)          — not the false alarm *rate* (POFD = b / (b + d))
* CSI (threat score) = a / (a + b + c)               — equals Intersection-over-Union of the positive class
* Frequency bias = (a + b) / (a + c)
with a = hits (TP), b = false alarms (FP), c = misses (FN), d = correct negatives (TN).

CRPS for an ensemble uses the energy form E|X − y| − ½ E|X − X′| (Gneiting & Raftery 2007); the
"fair" variant (Ferro 2014) uses m(m−1) in the second term. Gaussian CRPS uses the closed form of
Gneiting et al. (2005).

All functions ignore entries where the reference is invalid (NaN or masked) and report how many
samples were used, because an unreported denominator is a common way to overstate skill.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from typing import Any

import numpy as np


def _valid(y_true: np.ndarray, y_pred: np.ndarray, valid: np.ndarray | None) -> tuple[np.ndarray, np.ndarray]:
    yt, yp = np.asarray(y_true).ravel(), np.asarray(y_pred).ravel()
    if yt.shape != yp.shape:
        raise ValueError(f"shape mismatch {yt.shape} vs {yp.shape}")
    m = np.ones(yt.shape, bool) if valid is None else np.asarray(valid, bool).ravel()
    m &= np.isfinite(yt.astype(float)) & np.isfinite(yp.astype(float))
    return yt[m], yp[m]


def _div(a: float, b: float) -> float | None:
    return None if b == 0 else float(a) / float(b)


def contingency(y_true, y_pred, valid=None) -> dict[str, int]:
    yt, yp = _valid(y_true, y_pred, valid)
    t, p = yt.astype(bool), yp.astype(bool)
    return {"tp": int(np.sum(t & p)), "fp": int(np.sum(~t & p)), "fn": int(np.sum(t & ~p)), "tn": int(np.sum(~t & ~p))}


def categorical_scores(y_true, y_pred, valid=None, pixel_area_m2: float | np.ndarray | None = None) -> dict[str, Any]:
    """Binary detection scores. ``pixel_area_m2`` (scalar or per-pixel array) adds an area-error estimate."""
    c = contingency(y_true, y_pred, valid)
    a, b, cc, d = c["tp"], c["fp"], c["fn"], c["tn"]
    prec, rec = _div(a, a + b), _div(a, a + cc)
    out: dict[str, Any] = {
        **c, "n": a + b + cc + d,
        "precision": prec, "recall": rec, "pod": rec,
        "f1": None if prec is None or rec is None or (prec + rec) == 0 else 2 * prec * rec / (prec + rec),
        "iou": _div(a, a + b + cc), "csi": _div(a, a + b + cc),
        "far": _div(b, a + b), "pofd": _div(b, b + d), "accuracy": _div(a + d, a + b + cc + d),
        "frequency_bias": _div(a + b, a + cc),
        "positive_rate_reference": _div(a + cc, a + b + cc + d),
    }
    # Heidke skill score (accuracy relative to random chance)
    n = a + b + cc + d
    if n:
        exp = ((a + cc) * (a + b) + (cc + d) * (b + d)) / n
        out["hss"] = _div(a + d - exp, n - exp)
    if pixel_area_m2 is not None:
        yt, yp = _valid(y_true, y_pred, valid)
        if np.ndim(pixel_area_m2) == 0:
            ref_area, det_area = float(np.sum(yt.astype(bool))) * float(pixel_area_m2), float(np.sum(yp.astype(bool))) * float(pixel_area_m2)
        else:
            m = np.ones(np.asarray(y_true).size, bool) if valid is None else np.asarray(valid, bool).ravel()
            m &= np.isfinite(np.asarray(y_true, float).ravel()) & np.isfinite(np.asarray(y_pred, float).ravel())
            area = np.asarray(pixel_area_m2, float).ravel()[m]
            ref_area, det_area = float(np.sum(area[yt.astype(bool)])), float(np.sum(area[yp.astype(bool)]))
        out["reference_area_km2"] = ref_area / 1e6
        out["detected_area_km2"] = det_area / 1e6
        out["area_error_km2"] = (det_area - ref_area) / 1e6
        out["area_error_relative"] = _div(det_area - ref_area, ref_area)
    return out


def average_precision(y_true, score, valid=None) -> float | None:
    """PR-AUC as average precision (step-wise interpolation, no trapezoidal optimism)."""
    yt, s = _valid(y_true, score, valid)
    yt = yt.astype(bool)
    if yt.sum() == 0:
        return None
    order = np.argsort(-s, kind="mergesort")
    yt = yt[order]
    tp = np.cumsum(yt)
    k = np.arange(1, len(yt) + 1)
    precision = tp / k
    return float(np.sum(precision[yt]) / yt.sum())


def continuous_scores(obs, fc, valid=None) -> dict[str, Any]:
    o, f = _valid(obs, fc, valid)
    if o.size == 0:
        return {"n": 0, "mae": None, "rmse": None, "bias": None}
    e = f.astype(float) - o.astype(float)
    corr = float(np.corrcoef(o, f)[0, 1]) if o.size > 2 and np.std(o) > 0 and np.std(f) > 0 else None
    return {"n": int(o.size), "mae": float(np.mean(np.abs(e))), "rmse": float(np.sqrt(np.mean(e ** 2))), "bias": float(np.mean(e)),
            "error_sd": float(np.std(e, ddof=1)) if o.size > 1 else None, "correlation": corr}


def skill_score(score: float | None, reference: float | None, perfect: float = 0.0) -> float | None:
    """Generic skill score SS = (S − S_ref) / (S_perfect − S_ref); positive = better than the reference."""
    if score is None or reference is None or reference == perfect:
        return None
    return (score - reference) / (perfect - reference)


# ----------------------------------------------------------------------------- probabilistic
def brier(prob, outcome, valid=None) -> dict[str, Any]:
    o, p = _valid(outcome, prob, valid)
    if o.size == 0:
        return {"n": 0, "brier": None}
    if np.any((p < 0) | (p > 1)):
        raise ValueError("probabilities must lie in [0, 1]")
    o = o.astype(float)
    bs = float(np.mean((p - o) ** 2))
    base = float(np.mean(o))
    bs_clim = base * (1 - base)
    return {"n": int(o.size), "brier": bs, "base_rate": base, "brier_climatology": bs_clim,
            "brier_skill_score": skill_score(bs, bs_clim) if bs_clim > 0 else None}


def reliability(prob, outcome, bins: int = 10, valid=None) -> dict[str, Any]:
    """Reliability-diagram data and expected calibration error (ECE, sample-weighted)."""
    o, p = _valid(outcome, prob, valid)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1]), 0, bins - 1)
    rows, ece = [], 0.0
    for k in range(bins):
        m = idx == k
        n = int(m.sum())
        if n == 0:
            rows.append({"bin": [float(edges[k]), float(edges[k + 1])], "n": 0, "mean_forecast": None, "observed_frequency": None})
            continue
        mf, of = float(p[m].mean()), float(o[m].astype(float).mean())
        ece += n / max(1, o.size) * abs(mf - of)
        rows.append({"bin": [float(edges[k]), float(edges[k + 1])], "n": n, "mean_forecast": mf, "observed_frequency": of})
    return {"n": int(o.size), "bins": rows, "ece": float(ece) if o.size else None}


def crps_ensemble(members: np.ndarray, obs: np.ndarray, fair: bool = False) -> np.ndarray:
    """CRPS per case. members: (n_cases, m); obs: (n_cases,)."""
    x = np.asarray(members, float)
    y = np.asarray(obs, float)
    if x.ndim != 2 or x.shape[0] != y.shape[0]:
        raise ValueError("members must be (n_cases, m) and obs (n_cases,)")
    m = x.shape[1]
    t1 = np.mean(np.abs(x - y[:, None]), axis=1)
    xs = np.sort(x, axis=1)
    # Σ_i Σ_j |x_i − x_j| = 2 Σ_k (2k − m − 1) x_(k)  (sorted, k = 1..m)
    k = np.arange(1, m + 1)
    pair_sum = 2 * np.sum((2 * k - m - 1) * xs, axis=1)
    denom = m * (m - 1) if fair and m > 1 else m * m
    return t1 - 0.5 * pair_sum / denom


def crps_gaussian(mu, sigma, obs) -> np.ndarray:
    from scipy.stats import norm
    mu, sigma, y = (np.asarray(a, float) for a in (mu, sigma, obs))
    if np.any(sigma <= 0):
        raise ValueError("sigma must be positive")
    z = (y - mu) / sigma
    return sigma * (z * (2 * norm.cdf(z) - 1) + 2 * norm.pdf(z) - 1 / math.sqrt(math.pi))


def pinball(obs, q_pred, tau: float) -> float:
    o, q = _valid(obs, q_pred, None)
    d = o - q
    return float(np.mean(np.maximum(tau * d, (tau - 1) * d)))


def interval_coverage(obs, lower, upper) -> dict[str, Any]:
    o = np.asarray(obs, float).ravel()
    lo, hi = np.asarray(lower, float).ravel(), np.asarray(upper, float).ravel()
    m = np.isfinite(o) & np.isfinite(lo) & np.isfinite(hi)
    if not m.any():
        return {"n": 0, "coverage": None, "mean_width": None}
    inside = (o[m] >= lo[m]) & (o[m] <= hi[m])
    return {"n": int(m.sum()), "coverage": float(inside.mean()), "mean_width": float(np.mean(hi[m] - lo[m]))}


# ----------------------------------------------------------------------------- uncertainty of scores
def block_bootstrap(metric: Callable[[np.ndarray], float | None], groups: Sequence[Any], n_boot: int = 500, seed: int = 0,
                    alpha: float = 0.05) -> dict[str, Any]:
    """Percentile interval for ``metric(selected_group_indices)`` by resampling whole groups (chips, days,
    stations) with replacement — pixels within a scene are not independent, so they are never resampled
    individually."""
    uniq = list(dict.fromkeys(groups))
    if len(uniq) < 2:
        return {"n_groups": len(uniq), "interval": None, "note": "fewer than 2 independent groups: no interval can be estimated"}
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        v = metric(np.asarray(pick))
        if v is not None and np.isfinite(v):
            vals.append(v)
    if not vals:
        return {"n_groups": len(uniq), "interval": None, "note": "metric undefined in all resamples"}
    lo, hi = np.percentile(vals, [100 * alpha / 2, 100 * (1 - alpha / 2)])
    return {"n_groups": len(uniq), "interval": [float(lo), float(hi)], "confidence": 1 - alpha, "n_boot": len(vals)}


def pooled_scores_by_group(group_counts: list[dict[str, int]]) -> Callable[[np.ndarray], float | None]:
    """Helper for block_bootstrap of IoU/F1 from per-group contingency counts."""
    arr = np.array([[g["tp"], g["fp"], g["fn"]] for g in group_counts], float)

    def iou(idx: np.ndarray) -> float | None:
        tp, fp, fn = arr[idx].sum(axis=0)
        return None if tp + fp + fn == 0 else tp / (tp + fp + fn)
    return iou
