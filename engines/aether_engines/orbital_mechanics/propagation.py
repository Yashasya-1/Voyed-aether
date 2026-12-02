"""SGP4 propagation of general-perturbation (GP) element sets.

Inputs are CCSDS OMM records (CelesTrak JSON keywords). Outputs are
PROPAGATED ESTIMATES of position — they are not tracking measurements, and
their error grows with time from the element-set epoch.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np
from sgp4 import omm
from sgp4.api import Satrec
from skyfield.api import EarthSatellite, load, wgs84

_TS = load.timescale(builtin=True)  # bundled leap-second/ΔT tables: no network

METHODOLOGY = (
    "SGP4 (Vallado et al. 2006, `sgp4` package) propagation of 18 SDS/CelesTrak GP element sets in the TEME frame, "
    "transformed to ITRS and WGS84 geodetic coordinates with Skyfield."
)
LIMITATIONS = (
    "Positions are model estimates propagated from the element-set epoch, not tracking measurements.",
    "SGP4 accuracy degrades with time from epoch (order of kilometres per day for LEO); manoeuvres after the epoch are not captured.",
    "Element sets older than 7 days are flagged as stale; results from them should not be used operationally.",
)
STALE_AFTER_DAYS = 7.0


@dataclass(frozen=True)
class OrbitalObject:
    norad_id: int
    name: str
    epoch: datetime
    satrec: Satrec
    raw: dict[str, Any]

    @property
    def mean_motion_rev_per_day(self) -> float:
        return float(self.raw.get("MEAN_MOTION", self.satrec.no_kozai * 1440 / (2 * math.pi)))

    @property
    def inclination_deg(self) -> float:
        return math.degrees(self.satrec.inclo)


@dataclass(frozen=True)
class PropagatedState:
    norad_id: int
    name: str
    time: datetime
    latitude_deg: float
    longitude_deg: float
    altitude_km: float
    speed_km_s: float


def _epoch_from_omm(raw: dict[str, Any]) -> datetime:
    s = str(raw["EPOCH"]).rstrip("Z")
    dt = datetime.fromisoformat(s)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def objects_from_omm(records: Iterable[dict[str, Any]]) -> tuple[list[OrbitalObject], list[str]]:
    """Build SGP4 objects from OMM dicts; returns (objects, rejection reasons)."""
    objs: list[OrbitalObject] = []
    errors: list[str] = []
    for raw in records:
        try:
            raw = dict(raw)
            epoch = _epoch_from_omm(raw)
            # sgp4.omm requires fractional seconds; normalise EPOCH to the CCSDS form it expects.
            raw["EPOCH"] = epoch.strftime("%Y-%m-%dT%H:%M:%S.%f")
            sat = Satrec()
            omm.initialize(sat, raw)
            if sat.error:
                raise ValueError(f"sgp4 init error code {sat.error}")
            objs.append(OrbitalObject(int(raw["NORAD_CAT_ID"]), str(raw.get("OBJECT_NAME", "UNKNOWN")).strip(),
                                      epoch, sat, raw))
        except Exception as exc:  # noqa: BLE001 — collect and report per-record failures
            errors.append(f"{raw.get('OBJECT_NAME', '?')}: {exc}")
    return objs, errors


def element_age_days(obj: OrbitalObject, at: datetime) -> float:
    return (at - obj.epoch).total_seconds() / 86400.0


def propagate(obj: OrbitalObject, times: list[datetime]) -> list[PropagatedState]:
    """Propagate one object to the given UTC times. Invalid SGP4 states are dropped."""
    if not times:
        return []
    sat = EarthSatellite.from_satrec(obj.satrec, _TS)
    t = _TS.from_datetimes([tt.astimezone(UTC) for tt in times])
    geocentric = sat.at(t)
    sub = wgs84.geographic_position_of(geocentric)
    lat = np.atleast_1d(sub.latitude.degrees)
    lon = np.atleast_1d(sub.longitude.degrees)
    alt = np.atleast_1d(sub.elevation.km)
    vel = np.atleast_1d(np.linalg.norm(geocentric.velocity.km_per_s, axis=0))
    # Skyfield reports SGP4 failures through message; mask NaNs defensively.
    out: list[PropagatedState] = []
    for i, tt in enumerate(times):
        if not (np.isfinite(lat[i]) and np.isfinite(lon[i]) and np.isfinite(alt[i])):
            continue
        out.append(PropagatedState(obj.norad_id, obj.name, tt, float(lat[i]), float(lon[i]), float(alt[i]), float(vel[i])))
    return out


def ground_track(obj: OrbitalObject, start: datetime, minutes: int, step_s: int) -> list[PropagatedState]:
    if minutes <= 0 or step_s <= 0:
        raise ValueError("minutes and step_s must be positive")
    n = int(minutes * 60 // step_s) + 1
    times = [start + timedelta(seconds=i * step_s) for i in range(n)]
    return propagate(obj, times)


EARTH_RADIUS_KM = 6378.135  # WGS-72 equatorial radius used by SGP4's default constants
FRAME_NOTE = ("SGP4 outputs TEME (True Equator, Mean Equinox) state vectors; positions are converted to the Earth-fixed ITRS frame and "
              "WGS84 geodetic latitude/longitude/height with Skyfield. Element sets use WGS-72 constants, as the SGP4 model requires.")


def orbital_parameters(obj: OrbitalObject) -> dict:
    """Derived mean orbital parameters from the SGP4-initialised element set (Brouwer mean elements)."""
    s = obj.satrec
    re_km = getattr(s, "radiusearthkm", EARTH_RADIUS_KM)
    mu = getattr(s, "mu", 398600.8)                       # WGS-72 μ (km³/s²) used by SGP4
    xke = getattr(s, "xke", 60.0 / math.sqrt(re_km ** 3 / mu))
    n_brouwer = xke / s.a ** 1.5                           # rad/min, from SGP4's semi-major axis (Earth radii)
    period_min = 2 * math.pi / n_brouwer
    return {"norad_id": obj.norad_id, "name": obj.name, "epoch": obj.epoch.isoformat(),
            "inclination_deg": round(math.degrees(s.inclo), 4), "eccentricity": round(s.ecco, 7),
            "mean_motion_rev_per_day": round(1440.0 / period_min, 8), "period_min": round(period_min, 3),
            "semi_major_axis_km": round(s.a * re_km, 3),
            "apogee_altitude_km": round(s.alta * re_km, 2), "perigee_altitude_km": round(s.altp * re_km, 2),
            "regime": "LEO" if s.altp * re_km < 2000 else "GEO" if abs(period_min - 1436.07) < 30 else "MEO/HEO",
            "frame_note": FRAME_NOTE}
