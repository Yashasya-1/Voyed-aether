"""Official NOAA space weather scales (verified 2026-12-02, https://www.spaceweather.gov/noaa-scales-explanation).

The three scales measure different physical quantities and are never combined or compared:
  R (radio blackouts)        — GOES X-ray peak flux, 0.1–0.8 nm: R1 M1 (1e-5 W/m²), R2 M5, R3 X1 (1e-4), R4 X10, R5 X20 (2e-3)
  S (solar radiation storms) — GOES ≥10 MeV integral proton flux (pfu): S1 10, S2 100, S3 1e3, S4 1e4, S5 1e5
  G (geomagnetic storms)     — Kp: G1 5, G2 6, G3 7, G4 8 (incl. 9-), G5 9
"""

from __future__ import annotations

import math

R_THRESHOLDS = ((2e-3, "R5", "Extreme"), (1e-3, "R4", "Severe"), (1e-4, "R3", "Strong"), (5e-5, "R2", "Moderate"), (1e-5, "R1", "Minor"))
S_THRESHOLDS = ((1e5, "S5", "Extreme"), (1e4, "S4", "Severe"), (1e3, "S3", "Strong"), (1e2, "S2", "Moderate"), (10.0, "S1", "Minor"))
FLARE_CLASSES = (("X", 1e-4), ("M", 1e-5), ("C", 1e-6), ("B", 1e-7), ("A", 1e-8))


def r_scale(xray_long_w_m2: float) -> tuple[str | None, str]:
    if not math.isfinite(xray_long_w_m2) or xray_long_w_m2 <= 0:
        raise ValueError("X-ray flux must be positive")
    for th, lvl, label in R_THRESHOLDS:
        if xray_long_w_m2 >= th:
            return lvl, label
    return None, "Below R1"


def s_scale(proton_ge10mev_pfu: float) -> tuple[str | None, str]:
    if not math.isfinite(proton_ge10mev_pfu) or proton_ge10mev_pfu < 0:
        raise ValueError("proton flux must be non-negative")
    for th, lvl, label in S_THRESHOLDS:
        if proton_ge10mev_pfu >= th:
            return lvl, label
    return None, "Below S1"


def flare_class(xray_long_w_m2: float) -> str:
    """GOES flare class letter + multiplier, e.g. 3.1e-7 → 'B3.1', 1.2e-4 → 'X1.2'."""
    if xray_long_w_m2 <= 0:
        raise ValueError("flux must be positive")
    for letter, base in FLARE_CLASSES:
        if xray_long_w_m2 >= base:
            return f"{letter}{xray_long_w_m2 / base:.1f}"
    return f"A{xray_long_w_m2 / 1e-8:.1f}"


def dst_storm_category(dst_nt: float) -> str:
    """Gonzalez et al. (1994, JGR 99, 5771): moderate −50…−100 nT, intense < −100 nT.
    'Super-storm' (< −250 nT) is a convention used in the literature, not an official scale."""
    if dst_nt < -250:
        return "intense (super-storm by common literature convention, < −250 nT)"
    if dst_nt <= -100:
        return "intense (Dst ≤ −100 nT)"
    if dst_nt <= -50:
        return "moderate (−100 < Dst ≤ −50 nT)"
    if dst_nt <= -30:
        return "weak (−50 < Dst ≤ −30 nT)"
    return "no storm (Dst > −30 nT)"
