"""AETHER-EXP-S01 — orbital environmental exposure engine (v0.1.0).

What it does
* Orbit classification from mean elements (LEO / MEO / GEO-synchronous / HEO) with stated boundaries.
* Time-dependent position estimates by SGP4 propagation of public GP elements — an ESTIMATE, not tracking.
* Thermospheric mass density along the trajectory from NRLMSIS 2.0 for explicit F10.7 / F10.7a / Ap drivers
  (only where perigee < 1000 km, where drag matters).
* Preliminary drag sensitivity (AETHER-DRAG-001) only when mass, area and C_d were supplied with provenance.
* Correlation of the spacecraft's timeline with GLOBAL space-weather indices (Kp, Dst, GOES protons/X-rays).

What it does not do (labelled in every result)
* Global indices do not give the local plasma, radiation or charging environment at the spacecraft. Without a local
  model (e.g. AE9/AP9 radiation belts — not integrated), results are 'general space weather context'.
* No conjunction assessment, no re-entry prediction, no operational clearance.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from ..orbital_mechanics import drag as D
from ..orbital_mechanics import propagation as orb
from ..space_weather.scales import r_scale, s_scale

ENGINE = {"id": "AETHER-EXP-S01", "version": "0.1.0"}
GENERAL_CONTEXT = ("General space-weather context: the indices are global (Kp, Dst) or measured at GEO/L1 (GOES, DSCOVR/ACE). "
                   "They do not determine the local radiation, plasma or charging environment at this spacecraft.")
GEO_PERIOD_MIN = 1436.07   # sidereal day


def classify_orbit(perigee_km: float, apogee_km: float, period_min: float, eccentricity: float, inclination_deg: float) -> dict[str, Any]:
    """Boundaries: LEO apogee < 2,000 km; GEO-synchronous |P − 1436.07 min| ≤ 30 min and e < 0.05 (geostationary if
    i < 1°); HEO e ≥ 0.25 (e.g. Molniya, GTO); MEO otherwise (2,000 km to below GEO). Conventions after ESA/IADC usage."""
    if eccentricity >= 0.25:
        cls, label = "HEO", "Highly elliptical orbit"
    elif apogee_km < 2000:
        cls, label = "LEO", "Low Earth orbit"
    elif abs(period_min - GEO_PERIOD_MIN) <= 30 and eccentricity < 0.05:
        cls, label = "GEO", "Geostationary orbit" if inclination_deg < 1.0 else "Geosynchronous (inclined) orbit"
    else:
        cls, label = "MEO", "Medium Earth orbit"
    sub = None
    if cls == "LEO" and inclination_deg > 95 and inclination_deg < 105:
        sub = "near-polar / possibly sun-synchronous (verify with RAAN drift)"
    return {"class": cls, "label": label, "subclass": sub,
            "rule": "LEO apogee<2000 km; GEO |P−1436.07|≤30 min & e<0.05; HEO e≥0.25; else MEO"}


ENV_RELEVANCE = {
    "LEO": ["Thermospheric drag varies strongly with solar EUV (F10.7) and geomagnetic heating (Ap/Kp).",
            "High-inclination LEO passes through polar regions where solar energetic particles can reach lower altitudes during S-scale events.",
            "LEO orbits crossing the South Atlantic region pass through the inner radiation belt's lowest-altitude region (South Atlantic Anomaly); "
            "flux there needs a radiation-belt model (not integrated)."],
    "MEO": ["MEO lies within or near the outer electron radiation belt; belt intensity changes after geomagnetic storms (context only; no belt model integrated)."],
    "GEO": ["Geomagnetic storms and substorms are associated with energetic electron injections at GEO (surface/internal charging context).",
            "During extreme solar-wind compression the magnetopause can move inside GEO (context only)."],
    "HEO": ["HEO traverses the radiation belts each orbit; drag at perigee depends on perigee altitude and thermospheric state."],
}


def propagate_timeline(obj, start: datetime, end: datetime, step_s: int = 300, max_points: int = 2000) -> list[dict]:
    if end <= start:
        raise ValueError("end must be after start")
    n = int((end - start).total_seconds() // step_s) + 1
    if n > max_points:
        raise ValueError(f"timeline would have {n} points; increase the step or shorten the window (limit {max_points})")
    times = [start + timedelta(seconds=step_s * i) for i in range(n)]
    states = orb.propagate(obj, times)          # invalid SGP4 states are dropped by propagate()
    got = {st.time for st in states}
    out = [{"time": st.time.isoformat(), "latitude": st.latitude_deg, "longitude": st.longitude_deg,
            "altitude_km": st.altitude_km, "speed_km_s": st.speed_km_s} for st in states]
    out += [{"time": t.isoformat(), "error": "SGP4 returned no valid state"} for t in times if t not in got]
    out.sort(key=lambda r: r["time"])
    return out


def _near(series: Sequence[tuple[datetime, float | None]], t: datetime, window: timedelta) -> float | None:
    best = None
    for ts, v in series:
        if v is not None and abs(ts - t) <= window and (best is None or abs(ts - t) < best[0]):
            best = (abs(ts - t), v)
    return best[1] if best else None


def correlate(timeline: list[dict], kp: Sequence[tuple[datetime, float | None]] = (), dst: Sequence[tuple[datetime, float | None]] = (),
              protons: Sequence[tuple[datetime, float | None]] = (), xray: Sequence[tuple[datetime, float | None]] = ()) -> dict[str, Any]:
    """Attach the nearest-in-time global index values to each timeline sample and summarise concurrent conditions."""
    rows, max_kp, min_dst, max_p, max_x = [], None, None, None, None
    for r in timeline:
        if "error" in r:
            continue
        t = datetime.fromisoformat(r["time"])
        k = _near(kp, t, timedelta(hours=1, minutes=31))
        d = _near(dst, t, timedelta(minutes=31))
        p = _near(protons, t, timedelta(minutes=10))
        x = _near(xray, t, timedelta(minutes=5))
        rows.append({"time": r["time"], "altitude_km": r["altitude_km"], "kp": k, "dst_nT": d, "proton_flux_pfu": p, "xray_W_m2": x})
        max_kp = k if k is not None and (max_kp is None or k > max_kp) else max_kp
        min_dst = d if d is not None and (min_dst is None or d < min_dst) else min_dst
        max_p = p if p is not None and (max_p is None or p > max_p) else max_p
        max_x = x if x is not None and (max_x is None or x > max_x) else max_x
    g = None
    if max_kp is not None:
        ik = int(max_kp + 1e-9)
        g = 0 if ik < 5 else min(5, ik - 4)
    return {"samples": rows, "summary": {"max_kp": max_kp, "noaa_g": g, "min_dst_nT": min_dst, "max_proton_flux_pfu": max_p,
                                         "noaa_s": s_scale(max_p)[0] if max_p is not None else None,
                                         "max_xray_W_m2": max_x, "noaa_r": r_scale(max_x)[0] if max_x is not None else None},
            "label": "general_space_weather_context", "note": GENERAL_CONTEXT}


def assess(obj, start: datetime, end: datetime, step_s: int = 300, spacecraft: dict[str, dict] | None = None,
           drivers: dict[str, Any] | None = None, indices: dict[str, Sequence] | None = None, now: datetime | None = None) -> dict[str, Any]:
    """spacecraft: {key: {"value": v, "provenance": p, "source_reference": s}} for mass_kg, cross_section_m2, drag_coefficient.
    drivers: {"f107": .., "f107a": .., "ap": .., "source": "..."} for NRLMSIS (omit → density not computed)."""
    now = now or datetime.now(UTC)
    params = orb.orbital_parameters(obj)
    cls = classify_orbit(params["perigee_altitude_km"], params["apogee_altitude_km"], params["period_min"],
                         params["eccentricity"], params["inclination_deg"])
    tl = propagate_timeline(obj, start, end, step_s)
    age = orb.element_age_days(obj, now)
    out: dict[str, Any] = {
        "engine": ENGINE, "assessed_at": now.isoformat(), "norad_id": getattr(obj, "norad_id", None), "name": getattr(obj, "name", None),
        "orbit": params | {"classification": cls}, "element_age_days": round(age, 3),
        "propagation": {"method": "SGP4 (sgp4 library) from GP/OMM elements; TEME → ITRS → WGS-84", "frame_note": orb.FRAME_NOTE,
                        "nature": "estimated positions from propagation of published mean elements — not observed tracking data",
                        "accuracy_note": "SGP4 errors are typically ~1 km at epoch and grow by roughly 1–3 km per day for LEO",
                        "window": [start.isoformat(), end.isoformat()], "step_s": step_s, "samples": len(tl)},
        "timeline": tl, "environment_relevance": ENV_RELEVANCE[cls["class"]], "limitations": [GENERAL_CONTEXT,
            "No conjunction screening, re-entry prediction or operational clearance is provided."],
        "missing_information": [],
    }
    if age > 7:
        out["limitations"].append(f"Element set is {age:.1f} days old; propagated positions may be substantially in error.")
    good = [r for r in tl if "error" not in r]
    perigee = params["perigee_altitude_km"]
    # ---- thermospheric density
    if perigee < 1000:
        if drivers and all(k in drivers and drivers[k] is not None for k in ("f107", "f107a", "ap")):
            sub = good[:: max(1, len(good) // 200)]
            rho = D.msis_density([datetime.fromisoformat(r["time"]) for r in sub], [r["latitude"] for r in sub], [r["longitude"] for r in sub],
                                 [r["altitude_km"] for r in sub], drivers["f107"], drivers["f107a"], drivers["ap"])
            dens = [{"time": r["time"], "altitude_km": r["altitude_km"], "density_kg_m3": float(x)} for r, x in zip(sub, rho, strict=True)]
            out["thermosphere"] = {"model": "NRLMSIS 2.0 (Emmert et al. 2021) via pymsis", "drivers": drivers, "samples": dens,
                                   "min": min(d["density_kg_m3"] for d in dens), "max": max(d["density_kg_m3"] for d in dens),
                                   "note": "Drivers are daily/3-hourly global values; storm-time density can depart from NRLMSIS by tens of percent."}
        else:
            out["thermosphere"] = {"note": "F10.7, 81-day F10.7 and Ap drivers not supplied — density not computed"}
            out["missing_information"].append("space-weather drivers (F10.7, F10.7a, Ap)")
    else:
        out["thermosphere"] = {"note": f"perigee {perigee:.0f} km ≥ 1000 km: atmospheric drag is negligible for this assessment"}
    # ---- drag sensitivity
    need = ("mass_kg", "cross_section_m2", "drag_coefficient")
    sc = spacecraft or {}
    have = {k: sc[k] for k in need if k in sc and sc[k].get("value") is not None and sc[k].get("provenance") != "unknown"}
    missing = [k for k in need if k not in have]
    if perigee >= 1000:
        out["drag"] = {"status": "not_applicable"}
    elif missing:
        out["drag"] = {"status": "insufficient_information", "missing_parameters": missing,
                       "note": "Drag force/acceleration need verified or explicitly user-supplied mass, area and C_d. Nothing is assumed."}
        out["missing_information"] += missing
    elif "thermosphere" in out and "samples" in out["thermosphere"]:
        rho_med = sorted(d["density_kg_m3"] for d in out["thermosphere"]["samples"])[len(out["thermosphere"]["samples"]) // 2]
        alt_med = sorted(r["altitude_km"] for r in good)[len(good) // 2]
        v_rel = math.sqrt(D.MU_EARTH / (D.R_EARTH + alt_med * 1000)) - D.OMEGA_EARTH * (D.R_EARTH + alt_med * 1000) * math.cos(math.radians(params["inclination_deg"]))
        inp = D.DragInputs(rho_med, float(have["drag_coefficient"]["value"]), float(have["cross_section_m2"]["value"]), float(have["mass_kg"]["value"]), v_rel)
        out["drag"] = {"status": "preliminary", "inputs": {"density_kg_m3": rho_med, "altitude_km": alt_med, "v_rel_ms": v_rel,
                                                         "v_rel_method": "circular speed minus co-rotation projected by cos(i) (orbit-averaged approximation)",
                                                         "spacecraft": have},
                       "result": D.drag(inp, alt_med), "sensitivity": D.sensitivity(inp),
                       "note": "Preliminary: median density along the window, constant attitude/area. Not an orbital decay prediction."}
    else:
        out["drag"] = {"status": "insufficient_information", "missing_parameters": ["thermospheric density drivers"]}
    if indices:
        out["space_weather"] = correlate(tl, **{k: v for k, v in indices.items() if k in ("kp", "dst", "protons", "xray")})
    else:
        out["space_weather"] = {"label": "general_space_weather_context", "note": "no space-weather indices supplied for this window"}
    return out
