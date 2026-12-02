"""Preliminary atmospheric drag foundation (Phase 3, v0.1.0).

    F_drag = ½ · ρ · C_d · A · v_rel²          [kg m⁻³ · 1 · m² · m² s⁻²  = kg m s⁻² = N]
    a_drag = F_drag / m = ½ ρ v_rel² / B,       B = m / (C_d A)  [kg m⁻²]   (ballistic coefficient, this convention)
    v_rel  = v − ω⊕ × r                         (atmosphere co-rotating with the Earth; winds neglected)
    Ė      = −F_drag · |v_rel|                  (rate of orbital energy loss, W; magnitude along the relative wind)
    Circular-orbit decay (King-Hele 1987, co-rotation neglected):
           da/dt = −ρ · (C_d A / m) · √(μ a),   Δa per revolution = −2π ρ (C_d A / m) a²,   dP/dt = (3/2)(P/a) da/dt

Scope and honesty rules
* Every input must be supplied with provenance by the caller (verified spec, user value or an explicitly hypothetical
  reference spacecraft). This module never assumes a mass, area or C_d.
* Density comes from one of: a user value; NRLMSIS 2.0 (Emmert et al. 2021, via `pymsis`) with explicit F10.7/Ap inputs;
  or a static exponential reference atmosphere (Vallado 2013, Table 8-4) that has NO solar or geomagnetic dependence.
* Thermospheric density at 400 km varies by roughly an order of magnitude across the solar cycle and by a factor of
  several during storms; C_d (≈2–2.5 for free-molecular flow) and attitude-dependent area are often the largest
  uncertainties. These results are preliminary sensitivity estimates, not orbital decay or re-entry predictions.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import numpy as np

ENGINE = {"id": "AETHER-DRAG-001", "version": "0.1.0"}
MU_EARTH = 3.986004418e14          # m³ s⁻² (WGS-84 / IERS)
OMEGA_EARTH = 7.2921150e-5         # rad s⁻¹ (IERS conventions)
R_EARTH = 6378137.0                # m (WGS-84 equatorial)

# Vallado (2013), Fundamentals of Astrodynamics and Applications, 4th ed., Table 8-4 (exponential atmosphere):
# base altitude h0 [km], nominal density rho0 [kg/m³], scale height H [km]. Static reference — no solar/geomagnetic input.
EXPONENTIAL_TABLE: tuple[tuple[float, float, float], ...] = (
    (0, 1.225, 7.249), (25, 3.899e-2, 6.349), (30, 1.774e-2, 6.682), (40, 3.972e-3, 7.554), (50, 1.057e-3, 8.382),
    (60, 3.206e-4, 7.714), (70, 8.770e-5, 6.549), (80, 1.905e-5, 5.799), (90, 3.396e-6, 5.382), (100, 5.297e-7, 5.877),
    (110, 9.661e-8, 7.263), (120, 2.438e-8, 9.473), (130, 8.484e-9, 12.636), (140, 3.845e-9, 16.149),
    (150, 2.070e-9, 22.523), (180, 5.464e-10, 29.740), (200, 2.789e-10, 37.105), (250, 7.248e-11, 45.546),
    (300, 2.418e-11, 53.628), (350, 9.518e-12, 53.298), (400, 3.725e-12, 58.515), (450, 1.585e-12, 60.828),
    (500, 6.967e-13, 63.822), (600, 1.454e-13, 71.835), (700, 3.614e-14, 88.667), (800, 1.170e-14, 124.64),
    (900, 5.245e-15, 181.05), (1000, 3.019e-15, 268.00),
)


class DragInputError(ValueError):
    pass


def _pos(name: str, v: float) -> float:
    try:
        v = float(v)
    except (TypeError, ValueError):
        raise DragInputError(f"{name} must be a number") from None
    if not math.isfinite(v) or v <= 0:
        raise DragInputError(f"{name} must be a positive finite number")
    return v


# ----------------------------------------------------------------------------- density
def exponential_density(alt_km: float) -> float:
    """Static exponential reference density (kg/m³), 0–1000 km. Above 1000 km the 1000 km layer is extrapolated."""
    if alt_km < 0:
        raise DragInputError("altitude must be ≥ 0 km")
    base = EXPONENTIAL_TABLE[0]
    for row in EXPONENTIAL_TABLE:
        if alt_km >= row[0]:
            base = row
    h0, rho0, H = base
    return rho0 * math.exp(-(alt_km - h0) / H)


def msis_density(times: Sequence[datetime], lats: Sequence[float], lons: Sequence[float], alts_km: Sequence[float],
                 f107: float, f107a: float, ap: float, version: float = 2.0) -> np.ndarray:
    """Total mass density (kg/m³) from NRLMSIS via pymsis for explicit space-weather drivers (no automatic download)."""
    import pymsis
    for n, v in (("F10.7", f107), ("F10.7 81-day mean", f107a)):
        if not 50 <= v <= 400:
            raise DragInputError(f"{n} = {v} sfu is outside the physical range 50–400 sfu")
    if not 0 <= ap <= 400:
        raise DragInputError("Ap must be in 0–400")
    t = np.array([np.datetime64(x.replace(tzinfo=None)) for x in times])
    n = len(t)
    out = pymsis.calculate(t, np.asarray(lons, float), np.asarray(lats, float), np.asarray(alts_km, float),
                           f107s=np.full(n, f107), f107as=np.full(n, f107a), aps=np.full((n, 7), ap), version=version)
    # pymsis with equal-length arrays returns shape (n, 11); variable 0 is total mass density (kg/m³)
    rho = np.asarray(out)[..., 0].reshape(-1)
    return rho if rho.size == n else np.diag(np.asarray(out)[..., 0].reshape(n, -1))


# ----------------------------------------------------------------------------- kinematics
def relative_velocity(r_m: Sequence[float], v_ms: Sequence[float], corotation: bool = True) -> np.ndarray:
    """v_rel = v − ω⊕ẑ × r in an Earth-centred inertial-like frame (TEME is adequate at this level)."""
    r, v = np.asarray(r_m, float), np.asarray(v_ms, float)
    if not corotation:
        return v.copy()
    w = np.array([0.0, 0.0, OMEGA_EARTH])
    return v - np.cross(w, r)


def circular_speed(alt_km: float) -> float:
    return math.sqrt(MU_EARTH / (R_EARTH + alt_km * 1000.0))


@dataclass
class DragInputs:
    density_kg_m3: float
    drag_coefficient: float
    area_m2: float
    mass_kg: float
    v_rel_ms: float

    def validate(self) -> DragInputs:
        _pos("density", self.density_kg_m3)
        _pos("drag coefficient", self.drag_coefficient)
        _pos("area", self.area_m2)
        _pos("mass", self.mass_kg)
        _pos("relative velocity", self.v_rel_ms)
        if not 0.5 <= self.drag_coefficient <= 5:
            raise DragInputError("drag coefficient outside 0.5–5 (free-molecular values are typically 2–2.5)")
        if self.v_rel_ms > 12_000:
            raise DragInputError("relative velocity above 12 km/s is not a bound Earth orbit")
        if self.density_kg_m3 > 1.3:
            raise DragInputError("density above sea-level value")
        return self


def drag(inp: DragInputs, alt_km: float | None = None) -> dict[str, Any]:
    """Drag force, acceleration, power and (if alt given) circular-orbit decay rates, SI units throughout."""
    inp.validate()
    rho, cd, A, m, v = inp.density_kg_m3, inp.drag_coefficient, inp.area_m2, inp.mass_kg, inp.v_rel_ms
    F = 0.5 * rho * cd * A * v * v
    B = m / (cd * A)
    out: dict[str, Any] = {
        "force_N": F, "acceleration_m_s2": F / m, "ballistic_coefficient_kg_m2": B,
        "dynamic_pressure_Pa": 0.5 * rho * v * v, "power_dissipated_W": F * v,
        "specific_energy_loss_rate_J_kg_s": F * v / m,
    }
    if alt_km is not None:
        a = R_EARTH + alt_km * 1000.0
        P = 2 * math.pi * math.sqrt(a ** 3 / MU_EARTH)
        dadt = -rho * (cd * A / m) * math.sqrt(MU_EARTH * a)
        out |= {"semi_major_axis_m": a, "period_s": P, "da_dt_m_per_day": dadt * 86400,
                "da_per_rev_m": -2 * math.pi * rho * (cd * A / m) * a * a,
                "dP_dt_s_per_day": 1.5 * (P / a) * dadt * 86400,
                "decay_model": "King-Hele circular orbit, constant density, co-rotation neglected"}
    return out


ELASTICITY = {"density_kg_m3": 1.0, "drag_coefficient": 1.0, "area_m2": 1.0, "v_rel_ms": 2.0, "mass_kg": 0.0}
ACCEL_ELASTICITY = {"density_kg_m3": 1.0, "drag_coefficient": 1.0, "area_m2": 1.0, "v_rel_ms": 2.0, "mass_kg": -1.0}


def sensitivity(inp: DragInputs, perturbations: Sequence[float] = (-0.5, -0.2, 0.2, 0.5, 1.0),
                rel_uncertainty: dict[str, float] | None = None) -> dict[str, Any]:
    """One-at-a-time perturbation table for force and acceleration, analytic elasticities, and first-order
    uncertainty propagation (independent relative 1σ uncertainties):  (σ_a/a)² = Σ (e_i σ_i)²."""
    inp.validate()
    base = drag(inp)
    table = []
    for p in ("density_kg_m3", "drag_coefficient", "area_m2", "mass_kg", "v_rel_ms"):
        for f in perturbations:
            d = DragInputs(**(inp.__dict__ | {p: getattr(inp, p) * (1 + f)}))
            try:
                r = drag(d)
            except DragInputError as exc:
                table.append({"parameter": p, "change": f, "error": str(exc)})
                continue
            table.append({"parameter": p, "change": f,
                          "force_ratio": r["force_N"] / base["force_N"],
                          "acceleration_ratio": r["acceleration_m_s2"] / base["acceleration_m_s2"]})
    out: dict[str, Any] = {"baseline": base, "table": table, "force_elasticity": ELASTICITY, "acceleration_elasticity": ACCEL_ELASTICITY}
    if rel_uncertainty:
        unknown = set(rel_uncertainty) - set(ACCEL_ELASTICITY)
        if unknown:
            raise DragInputError(f"unknown parameters in uncertainty: {sorted(unknown)}")
        s2 = sum((ACCEL_ELASTICITY[k] * v) ** 2 for k, v in rel_uncertainty.items())
        out["acceleration_relative_uncertainty_1sigma"] = math.sqrt(s2)
        out["uncertainty_note"] = ("First-order (linearised) propagation assuming independent inputs; for density "
                                   "uncertainties of tens of percent or more the distribution is skewed and this underestimates the tails.")
    return out


def density_scenarios(alt_km: float, lat: float, lon: float, when: datetime) -> list[dict[str, Any]]:
    """Density at one location under contrasting, explicitly labelled driver assumptions (NRLMSIS 2.0) plus the static
    exponential reference. F10.7/Ap values are illustrative scenario inputs, not observations."""
    scen = [("solar minimum, quiet (F10.7=70, Ap=4)", 70, 70, 4), ("moderate activity (F10.7=150, Ap=15)", 150, 150, 15),
            ("solar maximum, quiet (F10.7=220, Ap=7)", 220, 220, 7), ("solar maximum, severe storm (F10.7=220, Ap=200)", 220, 220, 200)]
    out = [{"scenario": "static exponential reference (Vallado 2013 Tab. 8-4; no solar/geomagnetic dependence)",
            "density_kg_m3": exponential_density(alt_km), "model": "exponential"}]
    for label, f, fa, ap in scen:
        rho = float(msis_density([when], [lat], [lon], [alt_km], f, fa, ap)[0])
        out.append({"scenario": label, "density_kg_m3": rho, "model": "NRLMSIS 2.0 (pymsis)", "f107": f, "f107a": fa, "ap": ap})
    return out


def dimension_check() -> dict[str, str]:
    """Symbolic SI dimension bookkeeping used by the tests (kg, m, s exponents)."""
    def mul(*ds):
        out = {"kg": 0, "m": 0, "s": 0}
        for d in ds:
            for k, v in d.items():
                out[k] += v
        return out
    rho, A, v2 = {"kg": 1, "m": -3}, {"m": 2}, {"m": 2, "s": -2}
    F = mul(rho, A, v2)
    a = mul(F, {"kg": -1})
    return {"force": str(F), "acceleration": str(a), "newton": str({"kg": 1, "m": 1, "s": -2}), "m_s2": str({"kg": 0, "m": 1, "s": -2})}
