"""AETHER-ATM-001 — severe-weather environment indicators and statistical post-processing of NWP output.

Voyed does not run or train a weather model. This engine (1) derives descriptive indicators from
existing NWP fields and (2) post-processes NWP point forecasts against station observations with
lightweight, CPU-only statistical models, evaluated separately at each lead time. Skill is claimed only
at lead times where it is demonstrated on held-out data (``supported_leads``).

Indicator definitions
  * Deep-layer (≈0–6 km) bulk shear approximated by |V(500 hPa) − V(10 m)| (500 hPa ≈ 5.5 km).
  * WMAXSHEAR = √(2·CAPE) × shear (Taszarek et al. 2020, *J. Climate* 33, 10239–10261) — a descriptive
    composite; no calibrated probability is attached.
  * Default screening limits (configurable): CAPE ≥ 1000 J kg⁻¹, CIN > −50 J kg⁻¹, shear ≥ 10 m s⁻¹
    (organised convection is generally supported for deep-layer shear ≳ 10 m s⁻¹; Markowski & Richardson
    2010, *Mesoscale Meteorology in Midlatitudes*, ch. 8). These flag environments, not storms.
  * IMD 24-h rainfall categories (heavy 64.5, very heavy 115.6, extremely heavy 204.5 mm).
  * Pressure tendency over 3 h and 24 h (descriptive).

Post-processing models (per lead bucket, trained on a past period, tested on a later period)
  raw NWP · persistence · climatology · additive bias correction · linear MOS (OLS) ·
  gradient-boosting MOS · gradient-boosting quantile regression (10 %/90 %) for intervals.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

import numpy as np

from . import metrics as mt

ENGINE = {"id": "AETHER-ATM-001", "version": "0.1.0"}
SCREEN_DEFAULTS = {"cape_j_kg": 1000.0, "cin_j_kg": -50.0, "shear_m_s": 10.0}
IMD_RAIN_24H = ((204.5, "extremely heavy"), (115.6, "very heavy"), (64.5, "heavy"))
MIN_TRAIN = 200


# ----------------------------------------------------------------------------- indicators
def wind_vector(speed: float, direction_from_deg: float) -> tuple[float, float]:
    th = math.radians(direction_from_deg)
    return -speed * math.sin(th), -speed * math.cos(th)


def bulk_shear(sp_low: float, dir_low: float, sp_up: float, dir_up: float) -> float:
    u1, v1 = wind_vector(sp_low, dir_low)
    u2, v2 = wind_vector(sp_up, dir_up)
    return math.hypot(u2 - u1, v2 - v1)


def indicators(rows: Sequence[dict[str, Any]], issue_time: datetime | None = None, limits: dict[str, float] | None = None) -> dict[str, Any]:
    """rows: per valid time {time, cape, cin, wind_speed_10m, wind_direction_10m, wind_speed_500hPa, wind_direction_500hPa,
    pressure_msl, precipitation, wind_gusts_10m}. Missing inputs → that indicator is 'not available', never estimated."""
    lim = {**SCREEN_DEFAULTS, **(limits or {})}
    out, flags = [], []
    times = [r["time"] for r in rows]
    p = [r.get("pressure_msl") for r in rows]
    for i, r in enumerate(rows):
        e: dict[str, Any] = {"time": r["time"].isoformat()}
        if issue_time is not None:
            e["lead_h"] = round((r["time"] - issue_time).total_seconds() / 3600, 1)
        cape, cin = r.get("cape"), r.get("cin")
        sh = None
        if None not in (r.get("wind_speed_10m"), r.get("wind_direction_10m"), r.get("wind_speed_500hPa"), r.get("wind_direction_500hPa")):
            sh = bulk_shear(r["wind_speed_10m"], r["wind_direction_10m"], r["wind_speed_500hPa"], r["wind_direction_500hPa"])
        e.update(cape_j_kg=cape, cin_j_kg=cin, shear_0_500hpa_m_s=None if sh is None else round(sh, 2),
                 wmaxshear_m2_s2=None if cape is None or sh is None else round(math.sqrt(2 * max(cape, 0)) * sh, 1))
        for h, key in ((3, "pressure_tendency_3h_hpa"), (24, "pressure_tendency_24h_hpa")):
            j = _index_before(times, i, h)
            e[key] = None if j is None or p[i] is None or p[j] is None else round(p[i] - p[j], 2)
        conv = None
        if cape is not None and cin is not None and sh is not None:
            conv = cape >= lim["cape_j_kg"] and cin > lim["cin_j_kg"] and sh >= lim["shear_m_s"]
        e["convective_environment_screen"] = conv
        if conv:
            flags.append(e["time"])
        out.append(e)
    daily = _daily_rain(rows)
    return {"engine": ENGINE, "screen_limits": lim, "rows": out, "convective_screen_times": flags, "daily_rain": daily,
            "interpretation": ("Indicators describe the model-forecast environment. A flagged environment means ingredients for organised "
                               "convection are present in the model; it is not a storm forecast and carries no probability."),
            "missing": sorted({k for r in rows for k in ("cape", "cin", "wind_speed_500hPa") if r.get(k) is None})}


def _index_before(times: Sequence[datetime], i: int, hours: int) -> int | None:
    target = times[i].timestamp() - hours * 3600
    for j in range(i, -1, -1):
        if abs(times[j].timestamp() - target) < 1:
            return j
        if times[j].timestamp() < target:
            return None
    return None


def _daily_rain(rows: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
    acc: dict[str, list] = {}
    for r in rows:
        if r.get("precipitation") is None:
            continue
        acc.setdefault(r["time"].date().isoformat(), []).append(r["precipitation"])
    out = []
    for d, v in sorted(acc.items()):
        complete = len(v) >= 24
        tot = float(sum(v))
        cat = next((n for t, n in IMD_RAIN_24H if tot >= t), None) if complete else None
        out.append({"date": d, "total_mm": round(tot, 1), "hours": len(v), "complete_day": complete, "imd_category": cat})
    return out


# ----------------------------------------------------------------------------- post-processing
@dataclass
class PairedSet:
    """Forecast–observation pairs. Arrays share length n."""
    issue: np.ndarray          # datetime64
    valid: np.ndarray          # datetime64
    lead_bucket: np.ndarray    # str
    station: np.ndarray        # str
    forecast: np.ndarray       # raw NWP value
    observed: np.ndarray       # station observation (NaN if missing)
    persistence: np.ndarray    # observation at issue time (NaN if missing)
    extra: dict[str, np.ndarray] = field(default_factory=dict)

    def subset(self, m: np.ndarray) -> PairedSet:
        return PairedSet(self.issue[m], self.valid[m], self.lead_bucket[m], self.station[m], self.forecast[m], self.observed[m],
                         self.persistence[m], {k: v[m] for k, v in self.extra.items()})

    def __len__(self) -> int:
        return len(self.forecast)


def _cyc(valid: np.ndarray) -> np.ndarray:
    t = valid.astype("datetime64[h]")
    hour = (t - t.astype("datetime64[D]")).astype(int)
    doy = (t.astype("datetime64[D]") - t.astype("datetime64[Y]")).astype(int)
    return np.stack([np.sin(2 * np.pi * hour / 24), np.cos(2 * np.pi * hour / 24), np.sin(2 * np.pi * doy / 365.25), np.cos(2 * np.pi * doy / 365.25)], -1)


def design(ps: PairedSet) -> np.ndarray:
    cols = [ps.forecast[:, None], _cyc(ps.valid)] + [v[:, None] for _, v in sorted(ps.extra.items())]
    return np.concatenate(cols, axis=1).astype(float)


class PostProcessor:
    """Fits all methods for one lead bucket. Never uses observations from the evaluation period."""

    def __init__(self, seed: int = 0):
        self.seed = seed
        self.fitted = False

    def fit(self, train: PairedSet) -> PostProcessor:
        from sklearn.ensemble import HistGradientBoostingRegressor
        m = np.isfinite(train.forecast) & np.isfinite(train.observed)
        if m.sum() < MIN_TRAIN:
            raise ValueError(f"insufficient training pairs ({int(m.sum())} < {MIN_TRAIN})")
        tr = train.subset(m)
        self.n_train = len(tr)
        self.fc_range = (float(np.nanmin(tr.forecast)), float(np.nanmax(tr.forecast)))
        self.bias = float(np.mean(tr.forecast - tr.observed))
        hours = (tr.valid.astype("datetime64[h]") - tr.valid.astype("datetime64[D]")).astype(int)
        months = tr.valid.astype("datetime64[M]").astype(int) % 12
        self.clim = {}
        for st in np.unique(tr.station):
            for mo in range(12):
                for hr in range(24):
                    sel = (tr.station == st) & (months == mo) & (hours == hr)
                    if sel.sum() >= 3:
                        self.clim[(st, mo, hr)] = float(np.mean(tr.observed[sel]))
        X = design(tr)
        Xa = np.c_[np.ones(len(X)), X]
        self.ols, *_ = np.linalg.lstsq(Xa, tr.observed, rcond=None)
        from sklearn.ensemble import RandomForestRegressor
        from sklearn.linear_model import Ridge
        self.mu, self.sd = X.mean(axis=0), X.std(axis=0) + 1e-9
        self.ridge = Ridge(alpha=10.0).fit((X - self.mu) / self.sd, tr.observed)
        sub = np.random.default_rng(self.seed).permutation(len(X))[:60_000]          # bounded memory/time on CPU
        self.rf = RandomForestRegressor(n_estimators=100, max_depth=12, min_samples_leaf=20, n_jobs=-1, random_state=self.seed).fit(X[sub], tr.observed[sub])
        kw = dict(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=40, l2_regularization=1.0, random_state=self.seed)
        self.gbm = HistGradientBoostingRegressor(**kw).fit(X, tr.observed)
        self.q10 = HistGradientBoostingRegressor(loss="quantile", quantile=0.1, **kw).fit(X, tr.observed)
        self.q90 = HistGradientBoostingRegressor(loss="quantile", quantile=0.9, **kw).fit(X, tr.observed)
        self.fitted = True
        return self

    def predict(self, ps: PairedSet) -> dict[str, np.ndarray]:
        X = design(ps)
        hours = (ps.valid.astype("datetime64[h]") - ps.valid.astype("datetime64[D]")).astype(int)
        months = ps.valid.astype("datetime64[M]").astype(int) % 12
        clim = np.array([self.clim.get((s, mo, h), np.nan) for s, mo, h in zip(ps.station, months, hours, strict=True)])
        ood = (ps.forecast < self.fc_range[0] - 5) | (ps.forecast > self.fc_range[1] + 5)
        return {"raw": ps.forecast.astype(float), "persistence": ps.persistence.astype(float), "climatology": clim,
                "bias_corrected": ps.forecast - self.bias, "linear_mos": np.c_[np.ones(len(X)), X] @ self.ols,
                "ridge_mos": self.ridge.predict((X - self.mu) / self.sd), "rf_mos": self.rf.predict(X),
                "gbm_mos": self.gbm.predict(X), "q10": self.q10.predict(X), "q90": self.q90.predict(X), "out_of_range": ood}


ALL_METHODS = ("raw", "persistence", "climatology", "bias_corrected", "linear_mos", "ridge_mos", "rf_mos", "gbm_mos")
POSTPROCESSORS = ("bias_corrected", "linear_mos", "ridge_mos", "rf_mos", "gbm_mos")


def evaluate(pred: dict[str, np.ndarray], ps: PairedSet, block_days: bool = True, seed: int = 0) -> dict[str, Any]:
    """Scores every method on the SAME pairs. A method that is undefined for the whole subset (e.g. station
    climatology at a station never seen in training) is reported as not applicable instead of emptying the
    comparison for all other methods."""
    obs = ps.observed
    methods = tuple(k for k in ALL_METHODS if k in pred and np.isfinite(pred[k]).any())
    out: dict[str, Any] = {"n": int(np.isfinite(obs).sum()), "not_applicable": [k for k in ALL_METHODS if k not in methods]}
    common = np.isfinite(obs) & np.all([np.isfinite(pred[k]) for k in methods], axis=0)
    out["n_common"] = int(common.sum())
    for k in methods:
        out[k] = mt.continuous_scores(obs, pred[k], common)
    for k in methods:
        out[k]["mae_skill_vs_raw"] = mt.skill_score(out[k]["mae"], out["raw"]["mae"])
        out[k]["mae_skill_vs_persistence"] = mt.skill_score(out[k]["mae"], out["persistence"]["mae"])
    out["interval_10_90"] = mt.interval_coverage(obs[common], pred["q10"][common], pred["q90"][common])
    out["out_of_training_range_fraction"] = float(np.mean(pred["out_of_range"][common])) if common.any() else None
    if block_days and common.any():
        days = ps.valid[common].astype("datetime64[D]").astype(str)
        uniq = np.unique(days)
        err = {k: np.abs(pred[k][common] - obs[common]) for k in methods}
        by_day = {k: np.array([err[k][days == d].mean() for d in uniq]) for k in methods}
        for k in (m for m in POSTPROCESSORS if m in methods):
            diff = by_day["raw"] - by_day[k]          # positive = method better than raw
            diffp = by_day["persistence"] - by_day[k]
            b = mt.block_bootstrap(lambda idx, diff=diff: float(diff[idx].mean()), list(range(len(uniq))), 500, seed)
            bp = mt.block_bootstrap(lambda idx, diffp=diffp: float(diffp[idx].mean()), list(range(len(uniq))), 500, seed)
            out[k]["mae_improvement_vs_raw_95ci"] = b["interval"]
            out[k]["mae_improvement_vs_persistence_95ci"] = bp["interval"]
    return out


def supported_leads(val_by_lead: dict[str, dict[str, Any]], method: str) -> dict[str, Any]:
    """A lead bucket is 'supported' for ``method`` only if, on VALIDATION data, the day-block bootstrap 95 %
    interval of MAE improvement over BOTH raw NWP and persistence lies entirely above zero."""
    sup, rej = [], {}
    for lead, ev in val_by_lead.items():
        e = ev.get(method, {})
        a, b = e.get("mae_improvement_vs_raw_95ci"), e.get("mae_improvement_vs_persistence_95ci")
        if a and b and a[0] > 0 and b[0] > 0:
            sup.append(lead)
        else:
            rej[lead] = {"vs_raw": a, "vs_persistence": b}
    return {"method": method, "supported": sup, "not_supported": rej}


def persistence_by_lead(times: np.ndarray, obs: np.ndarray, leads_h: Sequence[int]) -> dict[int, dict[str, Any]]:
    """Persistence error from observations alone (obs(t) vs obs(t − L)); hourly regular series assumed, gaps → NaN."""
    t = times.astype("datetime64[h]").astype(np.int64)
    pos = {int(v): i for i, v in enumerate(t)}
    out = {}
    for L in leads_h:
        prev = np.array([obs[pos[v - L]] if (v - L) in pos else np.nan for v in t])
        out[L] = mt.continuous_scores(obs, prev)
    return out
