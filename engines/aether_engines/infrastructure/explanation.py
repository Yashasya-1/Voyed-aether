"""Deterministic scientific explanation layer (Phase 3, v0.1.0).

Builds structured explanations from engine outputs using fixed templates. Every number in the text is taken from the
structured inputs; nothing is generated. An optional LLM may later rephrase the `sections`, but must not add values —
the platform does not depend on one.
"""
from __future__ import annotations

from typing import Any

from .classification import get_type

ENGINE = {"id": "AETHER-EXPLAIN-001", "version": "0.1.0"}

VAR_LABEL = {"air_temperature_2m": "air temperature (2 m)", "surface_temperature": "surface temperature", "precipitation": "precipitation",
             "wind_speed_10m": "wind speed (10 m)", "wind_gusts_10m": "wind gusts (10 m)", "relative_humidity_2m": "relative humidity",
             "pressure_msl": "mean sea-level pressure", "shortwave_radiation": "shortwave radiation", "soil_moisture_surface": "surface soil moisture",
             "visibility": "visibility", "cloud_cover": "cloud cover", "wind_direction_10m": "wind direction", "kp_index": "Kp index"}

# Potential consequences that MAY warrant investigation — phrased as questions for engineers, never as conclusions.
CONSEQUENCES: dict[tuple[str, str], str] = {
    ("solar_farm", "air_temperature_2m"): "Check module and inverter temperature derating against the datasheet temperature coefficient.",
    ("solar_farm", "wind_gusts_10m"): "Check tracker stow behaviour and racking design wind speed against the gusts reported.",
    ("solar_farm", "precipitation"): "Check site drainage and inverter/transformer pad flood clearance.",
    ("wind_farm", "wind_gusts_10m"): "Check turbine cut-out events and control logs; 10 m model winds are not hub-height winds.",
    ("wind_farm", "wind_speed_10m"): "10 m winds must be extrapolated to hub height (shear assumptions) before comparison with power curves.",
    ("airport", "wind_speed_10m"): "Operational crosswind limits are aircraft- and operator-specific; compare with your operator's limits.",
    ("airport", "visibility"): "Model visibility is not an observation (METAR/RVR); confirm with aerodrome observations.",
    ("airport", "precipitation"): "Check runway contamination reporting and drainage.",
    ("bridge", "precipitation"): "Check scour-critical elements and waterway levels; rainfall alone does not indicate river stage.",
    ("highway", "precipitation"): "Check drainage, embankments and low-lying sections along the route.",
    ("railway", "air_temperature_2m"): "Rail temperature exceeds air temperature in sunshine; check against buckling-risk procedures.",
    ("transmission_line", "air_temperature_2m"): "Check conductor thermal ratings and sag clearances under high ambient temperature.",
    ("transmission_line", "kp_index"): "During strong geomagnetic storms check for geomagnetically induced currents per utility procedures.",
    ("electrical_substation", "kp_index"): "During strong geomagnetic storms check transformer GIC monitoring per utility procedures.",
    ("data_centre", "air_temperature_2m"): "Compare with the cooling plant design ambient temperature.",
}


def _fmt(v: float | None, unit: str | None) -> str:
    if v is None:
        return "not available"
    u = {"degC": "°C", "m3/m3": "m³/m³", "W/m2": "W/m²"}.get(unit or "", unit or "")
    return f"{v:.3g} {u}".strip()


def explain_terrestrial(asset: dict[str, Any], exposure: dict[str, Any], thresholds: dict[str, Any] | None,
                        parameters: list[dict[str, Any]], vulnerability: dict[str, Any] | None = None) -> dict[str, Any]:
    t = get_type(asset["category"])
    sections: dict[str, list[str]] = {"conditions": [], "asset": [], "data": [], "thresholds": [], "parameters_available": [],
                                      "parameters_missing": [], "investigate": [], "limitations": []}
    g = exposure.get("geometry", {})
    sections["asset"].append(f"{asset['name']} ({t.label}), geometry {g.get('kind')}; exposure sampled at "
                             f"{exposure['sampling']['distinct_grid_cells']} distinct model grid cell(s) — {exposure['sampling']['description']}.")
    for var, s in exposure.get("variables", {}).items():
        label, unit = VAR_LABEL.get(var, var), s.get("unit")
        parts = []
        if s.get("current") and s["current"].get("spatial"):
            parts.append(f"latest model value up to {_fmt(s['current']['spatial']['max'], unit)} (valid {s['current']['valid_time']})")
        if s.get("forecast") and s["forecast"].get("max"):
            fm = s["forecast"]["max"]
            parts.append(f"forecast maximum {_fmt(fm['value'], unit)} at {fm['time']} (lead {s['forecast']['lead_time_of_max_h']} h)")
        if s.get("past") and s["past"].get("max"):
            parts.append(f"recent maximum {_fmt(s['past']['max']['value'], unit)}")
        if parts:
            sections["conditions"].append(f"{label.capitalize()}: " + "; ".join(parts) + ".")
        else:
            sections["conditions"].append(f"{label.capitalize()}: no data returned.")
        if (t.code, var) in CONSEQUENCES:
            sections["investigate"].append(CONSEQUENCES[(t.code, var)])
    fp = exposure.get("fire_proximity")
    if fp and "detections_within_radius" in fp:
        sections["conditions"].append(f"Satellite thermal anomalies within {fp['radius_m'] / 1000:.0f} km: {fp['detections_within_radius']}"
                                      + (f"; nearest {fp['nearest_distance_m'] / 1000:.1f} km." if fp["nearest_distance_m"] is not None else "."))
    sections["data"] += [f"Source: {s}" for s in exposure.get("sources", [])] + [f"Resolution: {r}" for r in exposure.get("resolution", [])]
    if thresholds:
        if not thresholds.get("results"):
            sections["thresholds"].append("No operational thresholds are configured, so no limit comparison was made.")
        for r in thresholds.get("results", []):
            line = f"{r['name']} [{r['data_part']}]: {r['classification'].replace('_', ' ')} — {r['reason']}."
            if r.get("lead_time_hours") is not None:
                line += f" First forecast exceedance in {r['lead_time_hours']} h."
            sections["thresholds"].append(line)
        sections["limitations"].append(thresholds.get("disclaimer", ""))
    known = [p for p in parameters if p.get("provenance") != "unknown"]
    sections["parameters_available"] = [f"{p['key']} ({p['provenance'].replace('_', ' ')})" for p in known]
    schema_keys = {p.key for p in t.schema() if p.section == "engineering"}
    sections["parameters_missing"] = sorted(schema_keys - {p["key"] for p in known})
    if vulnerability:
        sections["limitations"].append(vulnerability.get("note", ""))
    sections["limitations"] += exposure.get("limitations", [])
    headline = _headline(thresholds)
    return {"engine": ENGINE, "headline": headline, "sections": sections, "deterministic": True}


def _headline(thresholds: dict[str, Any] | None) -> str:
    if not thresholds or not thresholds.get("results"):
        return "Exposure assessment only — no operational thresholds configured."
    return {"threshold_exceeded": "A configured operational threshold was exceeded.",
            "approaching_limits": "Conditions are approaching a configured operational threshold.",
            "within_limits": "Conditions are within the configured operational thresholds.",
            "insufficient_information": "Insufficient information to compare with the configured thresholds."}[thresholds["overall"]]


def explain_orbital(asset: dict[str, Any], exposure: dict[str, Any]) -> dict[str, Any]:
    o = exposure["orbit"]
    c = o["classification"]
    sections = {
        "asset": [f"{asset['name']} (NORAD {exposure.get('norad_id')}): {c['label']}, perigee {o['perigee_altitude_km']:.0f} km, "
                  f"apogee {o['apogee_altitude_km']:.0f} km, inclination {o['inclination_deg']:.2f}°, period {o['period_min']:.1f} min."],
        "data": [f"Positions are SGP4 estimates from element set of age {exposure['element_age_days']:.2f} days; not tracking measurements."],
        "conditions": [], "investigate": list(exposure.get("environment_relevance", [])), "parameters_missing": exposure.get("missing_information", []),
        "limitations": exposure.get("limitations", []),
    }
    sw = exposure.get("space_weather", {}).get("summary")
    if sw:
        sections["conditions"].append(f"Concurrent global space weather: max Kp {sw['max_kp']} (G{sw['noaa_g']}), min Dst {sw['min_dst_nT']} nT, "
                                      f"max ≥10 MeV protons {sw['max_proton_flux_pfu']} pfu, max X-ray {sw['max_xray_W_m2']} W/m² — general context only.")
    th = exposure.get("thermosphere", {})
    if "min" in th:
        sections["conditions"].append(f"NRLMSIS 2.0 density along the window {th['min']:.2e}–{th['max']:.2e} kg/m³ for drivers {th['drivers']}.")
    d = exposure.get("drag", {})
    if d.get("status") == "preliminary":
        sections["conditions"].append(f"Preliminary drag force {d['result']['force_N']:.3g} N, decay ≈ {d['result']['da_dt_m_per_day']:.3g} m/day "
                                      "(constant density, circular approximation).")
    elif d.get("status") == "insufficient_information":
        sections["conditions"].append("Drag not computed: missing " + ", ".join(d.get("missing_parameters", [])) + ".")
    return {"engine": ENGINE, "headline": f"{c['label']} — general space-weather context and preliminary drag foundation", "sections": sections,
            "deterministic": True}
