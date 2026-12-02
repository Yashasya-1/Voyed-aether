"""Standard internal data representation.

Scientific engines consume these types only — never a provider's raw format —
so swapping or adding a provider never changes engine code.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any


class ObservationKind(StrEnum):
    """What a value physically is. Model output is never labelled as a measurement."""
    DIRECT_OBSERVATION = "direct_observation"   # in-situ / instrument measurement (e.g. DSCOVR plasma, GOES X-ray)
    SATELLITE_DERIVED = "satellite_derived"     # retrieval from satellite radiances (e.g. FIRMS fire, CERES radiation, S2 reflectance)
    MODEL_OUTPUT = "model_output"               # NWP analysis / nowcast fields (not a forecast, not a measurement)
    FORECAST = "forecast"                       # model prediction for a future valid time
    REANALYSIS = "reanalysis"                   # assimilated historical model reconstruction (ERA5, MERRA-2)
    DERIVED_INDEX = "derived_index"             # index computed from observation networks (Kp, Dst)
    SIMULATED = "simulated"                     # synthetic / scenario / test-fixture data — never shown as real


class IndexStatus(StrEnum):
    REALTIME_ESTIMATE = "realtime_estimate"
    PROVISIONAL = "provisional"
    DEFINITIVE = "definitive"
    NOT_APPLICABLE = "not_applicable"


# Canonical variables: name -> (canonical unit, description)
VARIABLES: dict[str, tuple[str, str]] = {
    "air_temperature_2m": ("degC", "Air temperature at 2 m"),
    "air_temperature_2m_max": ("degC", "Daily maximum air temperature at 2 m"),
    "air_temperature_2m_min": ("degC", "Daily minimum air temperature at 2 m"),
    "surface_temperature": ("degC", "Skin / earth surface temperature"),
    "pressure_msl": ("hPa", "Mean sea-level pressure"),
    "surface_pressure": ("hPa", "Surface pressure"),
    "relative_humidity_2m": ("%", "Relative humidity at 2 m"),
    "dew_point_2m": ("degC", "Dew-point temperature at 2 m"),
    "precipitation": ("mm", "Precipitation accumulated over the record interval"),
    "wind_speed_10m": ("m/s", "Wind speed at 10 m"),
    "wind_speed_10m_max": ("m/s", "Daily maximum wind speed at 10 m"),
    "wind_direction_10m": ("deg", "Wind direction at 10 m (meteorological, from)"),
    "wind_gusts_10m": ("m/s", "Wind gusts at 10 m"),
    "cloud_cover": ("%", "Total cloud cover"),
    "visibility": ("m", "Horizontal visibility"),
    "shortwave_radiation": ("W/m2", "Downward shortwave radiation at the surface (interval mean)"),
    "cape": ("J/kg", "Convective available potential energy"),
    "soil_moisture_surface": ("m3/m3", "Volumetric soil moisture, top soil layer (layer depth recorded per source)"),
    "soil_wetness_surface": ("1", "Surface soil wetness fraction (0–1)"),
    # space weather
    "kp_index": ("1", "Planetary K index"),
    "dst_index": ("nT", "Disturbance storm-time index"),
    "solar_wind_speed": ("km/s", "Solar wind bulk proton speed"),
    "proton_density": ("cm-3", "Solar wind proton number density"),
    "proton_temperature": ("K", "Solar wind proton temperature"),
    "imf_bt": ("nT", "Interplanetary magnetic field magnitude"),
    "imf_bz_gsm": ("nT", "IMF Bz in GSM coordinates"),
    "xray_flux_long": ("W/m2", "GOES X-ray flux 0.1–0.8 nm"),
    "xray_flux_short": ("W/m2", "GOES X-ray flux 0.05–0.4 nm"),
    "proton_flux_ge10mev": ("pfu", "GOES integral proton flux >=10 MeV (pfu = particles cm-2 s-1 sr-1)"),
}


@dataclass(frozen=True)
class GeoPoint:
    latitude: float
    longitude: float
    elevation_m: float | None = None

    def __post_init__(self):
        if not (-90 <= self.latitude <= 90 and -180 <= self.longitude <= 180):
            raise ValueError(f"invalid coordinates {self.latitude}, {self.longitude}")


@dataclass(frozen=True)
class BBox:
    west: float
    south: float
    east: float
    north: float

    def __post_init__(self):
        if not (-180 <= self.west < self.east <= 180 and -90 <= self.south < self.north <= 90):
            raise ValueError("bbox must satisfy -180<=west<east<=180 and -90<=south<north<=90")

    @property
    def area_deg2(self) -> float:
        return (self.east - self.west) * (self.north - self.south)

    def as_list(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]


@dataclass
class Observation:
    source_id: str
    variable: str
    value: float | None          # None = missing (never imputed)
    unit: str
    time: datetime               # valid time, UTC
    kind: ObservationKind
    index_status: IndexStatus = IndexStatus.NOT_APPLICABLE
    location: GeoPoint | None = None
    platform: str | None = None  # instrument / spacecraft / model
    quality: str | None = None   # provider quality flag, verbatim
    issued_at: datetime | None = None  # forecast/model run time
    extra: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self):
        if self.time.tzinfo is None:
            raise ValueError("observation time must be timezone-aware (UTC)")
        self.time = self.time.astimezone(UTC)
        if self.value is not None and not math.isfinite(self.value):
            self.value = None
        if self.variable in VARIABLES and VARIABLES[self.variable][0] != self.unit:
            raise ValueError(f"{self.variable} must be in {VARIABLES[self.variable][0]}, got {self.unit}")

    @property
    def lead_time_hours(self) -> float | None:
        if self.issued_at is None:
            return None
        return (self.time - self.issued_at).total_seconds() / 3600

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["time"] = self.time.isoformat()
        d["issued_at"] = self.issued_at.isoformat() if self.issued_at else None
        d["kind"] = str(self.kind)
        d["index_status"] = str(self.index_status)
        d["lead_time_hours"] = self.lead_time_hours
        return d


@dataclass
class Provenance:
    source_id: str
    provider: str
    dataset: str
    url: str                      # request URL with credentials redacted
    retrieved_at: datetime
    licence: str
    attribution: str
    underlying_system: str        # the actual observing / modelling system behind the data
    from_cache: bool = False

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["retrieved_at"] = self.retrieved_at.isoformat()
        return d


@dataclass
class DataBundle:
    """Result of one adapter call: standardised observations + everything needed to judge them."""
    observations: list[Observation]
    provenance: Provenance
    requested_variables: list[str] = field(default_factory=list)
    missing_variables: list[str] = field(default_factory=list)   # requested but not provided by the source
    rejected_records: int = 0
    warnings: list[str] = field(default_factory=list)
    stale_after_hours: float | None = None

    @property
    def latest_time(self) -> datetime | None:
        times = [o.time for o in self.observations if o.value is not None]
        return max(times) if times else None

    def freshness(self, now: datetime | None = None) -> dict[str, Any]:
        now = now or datetime.now(UTC)
        latest = self.latest_time
        if latest is None:
            return {"status": "unavailable", "latest_time": None, "age_hours": None}
        age = (now - latest).total_seconds() / 3600
        stale = self.stale_after_hours is not None and age > self.stale_after_hours
        return {"status": "stale" if stale else "fresh", "latest_time": latest.isoformat(), "age_hours": round(age, 2)}

    def series(self, variable: str) -> list[Observation]:
        return [o for o in self.observations if o.variable == variable]
