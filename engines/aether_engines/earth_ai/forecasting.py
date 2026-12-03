"""AETHER-PRD-001 — probabilistic forecasting framework: forecast records, abstention, ensemble summaries,
calibration and extreme-value analysis.

Rules implemented here
  * Every forecast carries issue time, valid time, lead time (computed, never typed), coverage, variable,
    unit, model id/version, input sources and an explicit uncertainty representation.
  * A *probability* is issued only with a calibration record (held-out reliability, n ≥ 200 cases,
    expected calibration error ≤ 0.05). Otherwise the system reports ensemble quantiles or a raw
    ensemble relative frequency explicitly labelled "uncalibrated" — or abstains.
  * Abstention reasons: missing inputs, stale inputs, inputs outside the validated range, excessive model
    disagreement, calibration not established, insufficient record length (EVT).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

import numpy as np

from . import metrics as mt

ENGINE = {"id": "AETHER-PRD-001", "version": "0.1.0"}
CAL_MIN_CASES = 200
CAL_MAX_ECE = 0.05
EVT_MIN_YEARS = 20
UNCERTAINTY_TYPES = ("none", "ensemble_quantiles", "prediction_interval", "calibrated_probability", "uncalibrated_ensemble_frequency", "sensitivity_range")


@dataclass
class ForecastRecord:
    issue_time: datetime
    valid_time: datetime
    variable: str
    unit: str
    model_id: str
    model_version: str
    coverage: dict[str, Any]                         # GeoJSON geometry or {"bbox": [...]}
    input_sources: list[dict[str, Any]]
    value: float | None = None
    uncertainty: dict[str, Any] = field(default_factory=lambda: {"type": "none"})
    status: str = "issued"                           # issued | abstained
    abstention_reasons: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def __post_init__(self):
        if self.valid_time < self.issue_time:
            raise ValueError("valid_time precedes issue_time — that is an analysis or hindcast, not a forecast")
        if self.uncertainty.get("type") not in UNCERTAINTY_TYPES:
            raise ValueError(f"uncertainty type must be one of {UNCERTAINTY_TYPES}")
        if self.uncertainty.get("type") == "calibrated_probability" and not self.uncertainty.get("calibration_id"):
            raise ValueError("a calibrated probability must reference its calibration record")
        if self.status == "abstained" and self.value is not None:
            raise ValueError("an abstained forecast carries no value")

    @property
    def lead_time_hours(self) -> float:
        return (self.valid_time - self.issue_time).total_seconds() / 3600

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["issue_time"], d["valid_time"] = self.issue_time.isoformat(), self.valid_time.isoformat()
        d["lead_time_hours"] = round(self.lead_time_hours, 2)
        d["engine"] = ENGINE
        return d


# ----------------------------------------------------------------------------- abstention
def abstention_checks(inputs: dict[str, dict[str, Any]], now: datetime, max_age_hours: float = 12.0,
                      validated_ranges: dict[str, tuple[float, float]] | None = None, disagreement: dict[str, Any] | None = None,
                      required: tuple[str, ...] = ()) -> list[str]:
    """inputs: name → {"value": float|None, "time": datetime|None}. Returns reasons (empty → may issue)."""
    reasons = []
    for name in required:
        v = inputs.get(name)
        if v is None or v.get("value") is None:
            reasons.append(f"required input '{name}' is missing")
    for name, v in inputs.items():
        t = v.get("time")
        if t is not None and (now - t).total_seconds() / 3600 > max_age_hours:
            reasons.append(f"input '{name}' is stale ({(now - t).total_seconds() / 3600:.1f} h old; limit {max_age_hours} h)")
        rng = (validated_ranges or {}).get(name)
        if rng and v.get("value") is not None and not rng[0] <= v["value"] <= rng[1]:
            reasons.append(f"input '{name}'={v['value']} outside the validated range {list(rng)}")
    if disagreement and disagreement.get("excessive"):
        reasons.append(f"model disagreement {disagreement['spread']:.2f} exceeds tolerance {disagreement['tolerance']:.2f}")
    return reasons


def model_disagreement(values: dict[str, float | None], tolerance: float) -> dict[str, Any]:
    v = [x for x in values.values() if x is not None]
    if len(v) < 2:
        return {"spread": None, "tolerance": tolerance, "excessive": False, "note": "fewer than two models available"}
    spread = float(max(v) - min(v))
    return {"spread": spread, "tolerance": tolerance, "excessive": spread > tolerance, "models": values}


# ----------------------------------------------------------------------------- ensembles
def ensemble_summary(members: np.ndarray, threshold: float | None = None, above: bool = True) -> dict[str, Any]:
    x = np.asarray(members, float)
    x = x[np.isfinite(x)]
    if x.size < 2:
        return {"type": "none", "reason": "fewer than two ensemble members"}
    q = np.percentile(x, [10, 25, 50, 75, 90])
    out = {"type": "ensemble_quantiles", "members": int(x.size), "mean": float(x.mean()), "sd": float(x.std(ddof=1)),
           "quantiles": {"p10": float(q[0]), "p25": float(q[1]), "p50": float(q[2]), "p75": float(q[3]), "p90": float(q[4])}}
    if threshold is not None:
        frac = float(np.mean(x > threshold) if above else np.mean(x < threshold))
        out["member_fraction_beyond_threshold"] = {"value": frac, "threshold": threshold, "label": "uncalibrated ensemble relative frequency — not a probability"}
    return out


# ----------------------------------------------------------------------------- calibration
@dataclass
class CalibrationRecord:
    calibration_id: str
    method: str
    n_fit: int
    n_eval: int
    ece_eval: float
    brier_eval: float
    bss_eval: float | None
    xs: list[float]
    ys: list[float]

    @property
    def usable(self) -> bool:
        return self.n_eval >= CAL_MIN_CASES and self.ece_eval <= CAL_MAX_ECE

    def apply(self, p: np.ndarray) -> np.ndarray:
        return np.interp(np.asarray(p, float), self.xs, self.ys)


def fit_isotonic(raw_fit: np.ndarray, y_fit: np.ndarray, raw_eval: np.ndarray, y_eval: np.ndarray, calibration_id: str) -> CalibrationRecord:
    """Isotonic regression fitted on one period, *evaluated on a later, separate period*."""
    from sklearn.isotonic import IsotonicRegression
    iso = IsotonicRegression(y_min=0, y_max=1, out_of_bounds="clip").fit(raw_fit, y_fit)
    grid = np.linspace(0, 1, 101)
    ys = iso.predict(grid)
    pe = np.interp(raw_eval, grid, ys)
    rel = mt.reliability(pe, y_eval)
    br = mt.brier(pe, y_eval)
    return CalibrationRecord(calibration_id, "isotonic", int(len(y_fit)), int(len(y_eval)), float(rel["ece"] or 1.0), float(br["brier"]),
                             br["brier_skill_score"], grid.tolist(), ys.tolist())


def probability_or_abstain(raw_p: float, cal: CalibrationRecord | None) -> dict[str, Any]:
    if cal is None:
        return {"type": "none", "abstained": True, "reason": "no calibration record: probability not issued"}
    if not cal.usable:
        return {"type": "none", "abstained": True, "reason": f"calibration insufficient (n_eval={cal.n_eval}, ECE={cal.ece_eval:.3f}; need ≥{CAL_MIN_CASES}, ≤{CAL_MAX_ECE})"}
    return {"type": "calibrated_probability", "value": float(cal.apply(np.array([raw_p]))[0]), "calibration_id": cal.calibration_id,
            "calibration_ece": cal.ece_eval, "calibration_n": cal.n_eval}


# ----------------------------------------------------------------------------- extreme values
def gev_return_levels(annual_maxima: np.ndarray, return_periods=(2, 5, 10, 25, 50, 100), n_boot: int = 300, seed: int = 0) -> dict[str, Any]:
    """GEV fit (maximum likelihood, scipy) with non-parametric bootstrap intervals. Abstains below 20 years.
    Return periods longer than ~2× the record length are flagged as extrapolation."""
    from scipy.stats import genextreme
    x = np.asarray(annual_maxima, float)
    x = x[np.isfinite(x)]
    if x.size < EVT_MIN_YEARS:
        return {"status": "abstained", "reason": f"{x.size} annual maxima; at least {EVT_MIN_YEARS} required for a GEV fit"}
    c, loc, scale = genextreme.fit(x)
    rng = np.random.default_rng(seed)
    boots = []
    for _ in range(n_boot):
        s = rng.choice(x, x.size, replace=True)
        try:
            boots.append(genextreme.fit(s))
        except Exception:  # noqa: BLE001, S112 — rare non-convergence; the resample is skipped and counted
            continue
    levels = {}
    for T in return_periods:
        p = 1 - 1 / T
        est = float(genextreme.ppf(p, c, loc, scale))
        bl = [genextreme.ppf(p, *b) for b in boots]
        lo, hi = (np.percentile(bl, [2.5, 97.5]) if bl else (np.nan, np.nan))
        levels[str(T)] = {"level": est, "ci95": [float(lo), float(hi)], "extrapolation": T > 2 * x.size}
    return {"status": "ok", "n_years": int(x.size), "shape_scipy_c": float(c), "location": float(loc), "scale": float(scale),
            "return_levels": levels, "bootstrap_resamples": len(boots),
            "note": "scipy's shape c = −ξ (ξ: conventional GEV shape). Stationarity is assumed; trends violate this assumption."}
