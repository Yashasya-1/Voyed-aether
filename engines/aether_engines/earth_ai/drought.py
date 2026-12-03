"""AETHER-DRT-001 — drought indicators.

  SPI   McKee, Doesken & Kleist (1993); gamma fit per calendar month with the probability of zero
        handled as a mixed distribution H(x) = q + (1 − q)·G(x) (Lloyd-Hughes & Saunders 2002).
  SPEI  Vicente-Serrano, Beguería & López-Moreno (2010); climatic water balance D = P − PET fitted with a
        three-parameter log-logistic distribution by unbiased probability-weighted moments.
  PET   Hargreaves & Samani (1985) with extraterrestrial radiation from FAO-56 (Allen et al. 1998, eqs 21–25).
  VCI / TCI / VHI   Kogan (1995): VCI = 100 (NDVI − min)/(max − min); TCI = 100 (BTmax − BT)/(BTmax − BTmin);
        VHI = 0.5 VCI + 0.5 TCI, per calendar period over a multi-year reference.

Requirements enforced: ≥ 30 complete reference years for SPI/SPEI (WMO 2012 SPI User Guide recommends 30;
abstention otherwise), ≥ 10 years for VCI/TCI. Drought type follows accumulation scale (WMO 2012):
1–3 months meteorological, 3–6 months agricultural, 6–24 months hydrological; VCI/TCI/VHI agricultural.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np
from scipy.stats import gamma, norm

ENGINE = {"id": "AETHER-DRT-001", "version": "0.1.0"}
MIN_YEARS_SPI = 30
CATEGORIES = ((-2.0, "extreme drought"), (-1.5, "severe drought"), (-1.0, "moderate drought"), (1.0, "near normal"),
              (1.5, "moderately wet"), (2.0, "severely wet"), (math.inf, "extremely wet"))


def category(v: float | None) -> str | None:
    if v is None or not np.isfinite(v):
        return None
    if v <= -2.0:
        return "extreme drought"
    if v <= -1.5:
        return "severe drought"
    if v <= -1.0:
        return "moderate drought"
    if v < 1.0:
        return "near normal"
    if v < 1.5:
        return "moderately wet"
    if v < 2.0:
        return "severely wet"
    return "extremely wet"


def drought_type(scale_months: int) -> str:
    return "meteorological" if scale_months <= 2 else ("agricultural" if scale_months <= 6 else "hydrological")


def accumulate(monthly: np.ndarray, k: int) -> np.ndarray:
    x = np.asarray(monthly, float)
    out = np.full_like(x, np.nan)
    for i in range(k - 1, len(x)):
        w = x[i - k + 1:i + 1]
        out[i] = w.sum() if np.all(np.isfinite(w)) else np.nan
    return out


def _ref_mask(years: np.ndarray, ref: tuple[int, int]) -> np.ndarray:
    return (years >= ref[0]) & (years <= ref[1])


def spi(monthly_precip: Sequence[float], start_year: int, start_month: int, scale: int = 3, ref: tuple[int, int] = (1991, 2020)) -> dict[str, Any]:
    p = accumulate(np.asarray(monthly_precip, float), scale)
    n = len(p)
    months = (start_month - 1 + np.arange(n)) % 12
    years = start_year + (start_month - 1 + np.arange(n)) // 12
    rm = _ref_mask(years, ref)
    complete_years = len({int(y) for y in years[rm & np.isfinite(p)]})
    if complete_years < MIN_YEARS_SPI:
        return {"status": "abstained", "reason": f"reference period has {complete_years} years with data; ≥ {MIN_YEARS_SPI} required"}
    out = np.full(n, np.nan)
    params = {}
    for m in range(12):
        sel = rm & (months == m) & np.isfinite(p)
        x = p[sel]
        q = float(np.mean(x == 0))
        nz = x[x > 0]
        if nz.size < 10:
            params[m] = {"status": "insufficient non-zero values"}
            continue
        a, loc, scl = gamma.fit(nz, floc=0)
        params[m] = {"alpha": float(a), "beta": float(scl), "p_zero": q}
        idx = (months == m) & np.isfinite(p)
        H = q + (1 - q) * gamma.cdf(p[idx], a, loc=0, scale=scl)
        out[idx] = norm.ppf(np.clip(H, 1e-6, 1 - 1e-6))
    return {"status": "ok", "engine": ENGINE, "index": f"SPI-{scale}", "drought_type": drought_type(scale), "reference_period": list(ref),
            "values": [None if not np.isfinite(v) else round(float(v), 3) for v in out], "categories": [category(v) for v in out],
            "fit": {str(k + 1): v for k, v in params.items()},
            "notes": ["Values are clipped to ±4.75 σ by the probability clamp.", "Gamma fitted by maximum likelihood with location fixed at 0."]}


# ----------------------------------------------------------------------------- PET and SPEI
def extraterrestrial_radiation_mj(lat_deg: float, doy: int) -> float:
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * doy / 365)
    delta = 0.409 * math.sin(2 * math.pi * doy / 365 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    return 24 * 60 / math.pi * 0.0820 * dr * (ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws))


def hargreaves_pet_mm_day(tmin: float, tmax: float, lat: float, doy: int) -> float:
    ra = extraterrestrial_radiation_mj(lat, doy)
    tmean = (tmin + tmax) / 2
    return max(0.0023 * 0.408 * ra * (tmean + 17.8) * math.sqrt(max(tmax - tmin, 0.0)), 0.0)


def _pwm(x: np.ndarray) -> tuple[float, float, float]:
    x = np.sort(x)
    n = x.size
    i = np.arange(1, n + 1)
    w0 = x.mean()
    w1 = np.sum((n - i) / (n - 1) * x) / n
    w2 = np.sum((n - i) * (n - i - 1) / ((n - 1) * (n - 2)) * x) / n
    return w0, w1, w2


def loglogistic_fit(x: np.ndarray) -> tuple[float, float, float]:
    """Vicente-Serrano et al. (2010) eqs. 4–6 (PWMs of order 0–2 with ws = Σ (1 − F)^s weights)."""
    w0, w1, w2 = _pwm(x)
    beta = (2 * w1 - w0) / (6 * w1 - w0 - 6 * w2)
    alpha = (w0 - 2 * w1) * beta / (math.gamma(1 + 1 / beta) * math.gamma(1 - 1 / beta))
    gamma_ = w0 - alpha * math.gamma(1 + 1 / beta) * math.gamma(1 - 1 / beta)
    return alpha, beta, gamma_


def spei(monthly_balance: Sequence[float], start_year: int, start_month: int, scale: int = 3, ref: tuple[int, int] = (1991, 2020)) -> dict[str, Any]:
    d = accumulate(np.asarray(monthly_balance, float), scale)
    n = len(d)
    months = (start_month - 1 + np.arange(n)) % 12
    years = start_year + (start_month - 1 + np.arange(n)) // 12
    rm = _ref_mask(years, ref)
    complete_years = len({int(y) for y in years[rm & np.isfinite(d)]})
    if complete_years < MIN_YEARS_SPI:
        return {"status": "abstained", "reason": f"reference period has {complete_years} years with data; ≥ {MIN_YEARS_SPI} required"}
    out = np.full(n, np.nan)
    params = {}
    for m in range(12):
        x = d[rm & (months == m) & np.isfinite(d)]
        try:
            a, b, g = loglogistic_fit(x)
            if not (b > 1 and a > 0):
                raise ValueError("log-logistic shape outside the valid range (β must exceed 1)")
        except (ValueError, ZeroDivisionError) as exc:
            params[m] = {"status": f"fit failed: {exc}"}
            continue
        params[m] = {"alpha": a, "beta": b, "gamma": g}
        idx = (months == m) & np.isfinite(d)
        z = np.maximum(d[idx] - g, 1e-9)
        F = 1.0 / (1.0 + (a / z) ** b)
        out[idx] = norm.ppf(np.clip(F, 1e-6, 1 - 1e-6))
    return {"status": "ok", "engine": ENGINE, "index": f"SPEI-{scale}", "drought_type": drought_type(scale), "reference_period": list(ref),
            "values": [None if not np.isfinite(v) else round(float(v), 3) for v in out], "categories": [category(v) for v in out],
            "fit": {str(k + 1): v for k, v in params.items()}}


# ----------------------------------------------------------------------------- vegetation / temperature condition
def condition_indices(ndvi: np.ndarray, ndvi_ref: np.ndarray, bt: np.ndarray | None = None, bt_ref: np.ndarray | None = None,
                      ref_years: int = 0) -> dict[str, Any]:
    """ndvi_ref / bt_ref: (years, …) stacks for the same calendar period. Arrays broadcast over space."""
    if ref_years < 10:
        return {"status": "abstained", "reason": f"{ref_years} reference years; ≥ 10 required for VCI/TCI"}
    mn, mx = np.nanmin(ndvi_ref, 0), np.nanmax(ndvi_ref, 0)
    with np.errstate(invalid="ignore", divide="ignore"):
        vci = 100 * (ndvi - mn) / (mx - mn)
    out: dict[str, Any] = {"status": "ok", "engine": ENGINE, "vci": vci, "drought_type": "agricultural"}
    if bt is not None and bt_ref is not None:
        bmn, bmx = np.nanmin(bt_ref, 0), np.nanmax(bt_ref, 0)
        with np.errstate(invalid="ignore", divide="ignore"):
            tci = 100 * (bmx - bt) / (bmx - bmn)
        out["tci"] = tci
        out["vhi"] = 0.5 * vci + 0.5 * tci
    out["interpretation"] = "VCI/VHI < 40 is commonly interpreted as vegetation stress (Kogan 1995); clouds, irrigation and crop calendars confound the signal."
    return out
