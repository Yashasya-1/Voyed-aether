"""Single source of truth for the development status of every scientific module.

The web UI renders these statuses verbatim. A module may only be marked
`validated` once it has a documented validation report (see docs/validation.md).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Literal

Status = Literal["planned", "in_development", "experimental", "validated", "deprecated"]


@dataclass(frozen=True)
class EngineInfo:
    id: str
    name: str
    package: str
    status: Status
    phase: int
    summary: str
    validation: str
    data_sources: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["data_sources"] = list(self.data_sources)
        return d


ENGINE_REGISTRY: tuple[EngineInfo, ...] = (
    EngineInfo(
        "kp-noaa-gscale", "Geomagnetic storm classification (Kp → NOAA G-scale)", "space_weather",
        "experimental", 2,
        "Deterministic mapping of NOAA SWPC planetary Kp to the NOAA G1–G5 storm scale.",
        "Unit-tested against the published NOAA scale thresholds. No skill claim is made: this is a classification, not a forecast.",
        ("noaa-swpc-kp",),
    ),
    EngineInfo(
        "sgp4-propagation", "SGP4 orbit propagation", "orbital_mechanics",
        "experimental", 5,
        "Propagates CelesTrak OMM element sets with SGP4 and converts to WGS84 geodetic coordinates.",
        "Unit-tested for internal consistency (Skyfield vs. direct sgp4) and physical plausibility. "
        "Not yet backtested against precision ephemerides; typical SGP4 error grows ~1–3 km/day from epoch for LEO.",
        ("celestrak-gp",),
    ),
    EngineInfo("solar-wind", "Solar wind & IMF monitoring", "space_weather", "planned", 2,
               "DSCOVR/ACE real-time plasma and magnetometer series.", "Not implemented.", ("noaa-swpc-solar-wind",)),
    EngineInfo("atmospheric-hazard", "Atmospheric hazard analysis", "atmospheric", "planned", 4,
               "Regional temperature, wind, precipitation and pressure hazard detection from forecast grids.",
               "Not implemented. Planned baseline: GFS deterministic forecast vs. ERA5.", ("noaa-gfs", "ecmwf-era5")),
    EngineInfo("sar-flood-extent", "Satellite flood detection", "earth_observation", "planned", 4,
               "Sentinel-1 SAR change-detection flood mapping.",
               "Not implemented. Planned metric: IoU against reference flood maps.", ("esa-sentinel-1",)),
    EngineInfo("wildfire", "Wildfire intelligence", "earth_observation", "planned", 4,
               "Active-fire detections and asset proximity.", "Not implemented.", ("nasa-firms",)),
    EngineInfo("drag-estimate", "Preliminary atmospheric drag assessment", "orbital_mechanics", "planned", 5,
               "Drag acceleration from user-supplied mass, area and Cd with an empirical density model.",
               "Not implemented.", ()),
    EngineInfo("infrastructure-risk", "Infrastructure risk engine", "infrastructure_risk", "planned", 6,
               "Ordinal hazard × exposure × vulnerability assessment with explicit abstention.",
               "Not implemented. Scores will be ordinal indices, never presented as probabilities.", ()),
)


def get_engine(engine_id: str) -> EngineInfo | None:
    return next((e for e in ENGINE_REGISTRY if e.id == engine_id), None)
