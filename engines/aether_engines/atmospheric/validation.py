"""Method comparison for anomaly detection on daily series with event labels.

Compares a simple fixed-threshold baseline with seasonal-percentile, robust-z (MAD) and Isolation Forest
detectors, reporting precision, recall, F1 and false-alarm ratio. Used by validation experiments; reports
`insufficient_labels` when fewer than 5 positive days are available.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date

import numpy as np

from . import stats


def _metrics(pred: set[date], truth: set[date], universe: set[date]) -> dict:
    tp, fp, fn = len(pred & truth), len(pred - truth), len(truth - pred)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = 2 * precision * recall / (precision + recall) if precision and recall else 0.0 if precision is not None and recall is not None else None
    far = fp / (tp + fp) if tp + fp else None
    return {"tp": tp, "fp": fp, "fn": fn, "tn": len(universe) - tp - fp - fn, "precision": precision, "recall": recall, "f1": f1, "false_alarm_ratio": far}


def compare_methods(series: Sequence[tuple[date, float | None]], history: Sequence[tuple[date, float | None]], truth_days: set[date],
                    fixed_threshold: float, percentile: float = 90, z_threshold: float = 2.0, contamination: float = 0.05) -> dict:
    days = [d for d, v in series if v is not None]
    if len(truth_days & set(days)) < 5:
        return {"status": "insufficient_labels", "positive_days": len(truth_days & set(days))}
    excl = {d.year for d in days}
    vals = {d: v for d, v in series if v is not None}
    pred: dict[str, set[date]] = {"baseline_fixed_threshold": {d for d in days if vals[d] >= fixed_threshold}, "seasonal_percentile": set(), "robust_z_mad": set()}
    for d in days:
        ref = stats.seasonal_reference(history, d, 7, excl)
        if ref.size >= 30:
            if vals[d] > np.percentile(ref, percentile):
                pred["seasonal_percentile"].add(d)
            z = stats.robust_z(vals[d], ref)
            if z is not None and z >= z_threshold:
                pred["robust_z_mad"].add(d)
    try:
        from sklearn.ensemble import IsolationForest
        hist_vals = np.array([[v] for _, v in history if v is not None])
        model = IsolationForest(contamination=contamination, random_state=0).fit(hist_vals)
        flags = model.predict(np.array([[vals[d]] for d in days]))
        # Isolation Forest is two-sided; keep only high-side outliers for a heat comparison.
        med = float(np.median(hist_vals))
        pred["isolation_forest"] = {d for d, f in zip(days, flags, strict=True) if f == -1 and vals[d] > med}
    except ImportError:
        pred["isolation_forest"] = set()
    universe = set(days)
    return {"status": "ok", "n_days": len(days), "positive_days": len(truth_days & universe),
            "methods": {k: _metrics(v, truth_days & universe, universe) for k, v in pred.items()},
            "parameters": {"fixed_threshold": fixed_threshold, "percentile": percentile, "z_threshold": z_threshold, "if_contamination": contamination},
            "caveat": "Isolation Forest here sees only the value (not day-of-year), so it cannot account for seasonality."}
