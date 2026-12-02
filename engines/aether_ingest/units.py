"""Unit standardisation. Every conversion is explicit; unknown units raise."""

from __future__ import annotations

from collections.abc import Callable

_ALIASES = {
    "°C": "degC", "C": "degC", "celsius": "degC", "degC": "degC",
    "K": "K", "kelvin": "K",
    "°F": "degF",
    "hPa": "hPa", "mb": "hPa", "mbar": "hPa", "Pa": "Pa", "kPa": "kPa",
    "%": "%",
    "mm": "mm", "mm/day": "mm", "mm/h": "mm", "inch": "in",
    "km/h": "km/h", "kmh": "km/h", "m/s": "m/s", "ms": "m/s", "mph": "mph", "kn": "kn", "knots": "kn",
    "°": "deg", "deg": "deg",
    "W/m²": "W/m2", "W/m2": "W/m2", "W/m^2": "W/m2",
    "kW-hr/m^2/day": "kWh/m2/day", "kWh/m2/day": "kWh/m2/day", "MJ/m^2/day": "MJ/m2/day", "MJ/m2/day": "MJ/m2/day",
    "J/kg": "J/kg",
    "m³/m³": "m3/m3", "m3/m3": "m3/m3",
    "m": "m", "km": "km", "ft": "ft",
    "1": "1", "": "1", "nT": "nT", "km/s": "km/s", "cm-3": "cm-3", "p/cc": "cm-3", "pfu": "pfu",
}

_CONVERSIONS: dict[tuple[str, str], Callable[[float], float]] = {
    ("K", "degC"): lambda v: v - 273.15,
    ("degF", "degC"): lambda v: (v - 32.0) * 5.0 / 9.0,
    ("Pa", "hPa"): lambda v: v / 100.0,
    ("kPa", "hPa"): lambda v: v * 10.0,
    ("km/h", "m/s"): lambda v: v / 3.6,
    ("mph", "m/s"): lambda v: v * 0.44704,
    ("kn", "m/s"): lambda v: v * 0.514444,
    ("in", "mm"): lambda v: v * 25.4,
    ("km", "m"): lambda v: v * 1000.0,
    ("ft", "m"): lambda v: v * 0.3048,
    # Daily insolation → mean irradiance over 24 h
    ("kWh/m2/day", "W/m2"): lambda v: v * 1000.0 / 24.0,
    ("MJ/m2/day", "W/m2"): lambda v: v * 1e6 / 86400.0,
}


def normalise_unit(unit: str) -> str:
    u = (unit or "").strip()
    if u not in _ALIASES:
        raise ValueError(f"unknown unit {unit!r}")
    return _ALIASES[u]


def convert(value: float | None, from_unit: str, to_unit: str) -> float | None:
    if value is None:
        return None
    f, t = normalise_unit(from_unit), normalise_unit(to_unit)
    if f == t:
        return float(value)
    fn = _CONVERSIONS.get((f, t))
    if fn is None:
        raise ValueError(f"no conversion from {from_unit} to {to_unit}")
    return fn(float(value))


def dynamic_pressure_npa(density_cm3: float, speed_km_s: float) -> float:
    """Solar wind ram pressure P = m_p n v² in nPa (protons only; alphas neglected).
    1.6726e-27 kg × n[cm-3]·1e6 × (v[km/s]·1e3)² Pa = 1.6726e-6 n v² nPa."""
    return 1.6726e-6 * density_cm3 * speed_km_s ** 2
