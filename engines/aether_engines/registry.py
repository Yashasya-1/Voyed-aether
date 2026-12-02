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
    EngineInfo("drag-estimate", "AETHER-DRAG-001 preliminary atmospheric drag foundation", "orbital_mechanics", "experimental", 3,
               "F = ½ρC_dAv² with co-rotation, ballistic coefficient, King-Hele circular decay rate, sensitivity and first-order "
               "uncertainty; density from user value, NRLMSIS 2.0 (pymsis) or a static exponential reference.",
               "Analytic reference cases, dimensional checks and NRLMSIS behaviour tests. Not an orbital-decay prediction; "
               "full orbital environment forecasting is Phase 5.", ()),
    EngineInfo("geo-001", "AETHER-GEO-001 geospatial intelligence", "geospatial", "experimental", 3,
               "Geodesic distance/area/buffer, CRS transforms, overlap, sampling of extended assets, raster sampling, zonal "
               "statistics, raster-to-vector, Horn slope, STR-tree proximity; CSV/GeoJSON/KML/KMZ/GeoPackage import.",
               "Vincenty (1975) geodesic reference, ellipsoidal quadrangle areas, synthetic rasters with known answers.", ()),
    EngineInfo("exp-e01", "AETHER-EXP-E01 terrestrial exposure", "exposure", "experimental", 3,
               "Associates model output, forecasts, reanalysis and FIRMS detections with asset geometries (spatial worst case).",
               "Synthetic-series tests. Real-data demonstrations pending network access.", ("open-meteo", "nasa-power", "nasa-firms")),
    EngineInfo("exp-s01", "AETHER-EXP-S01 orbital exposure", "exposure", "experimental", 3,
               "Orbit classification, SGP4 timelines, NRLMSIS density along track, general space-weather context correlation.",
               "Synthetic orbit classes and behaviour tests; global indices labelled as general context only.", ("celestrak-gp", "gfz-kp", "noaa-swpc")),
    EngineInfo("thr-001", "AETHER-THR-001 operational threshold evaluation", "thresholds", "experimental", 3,
               "Upper/lower, duration, multi-condition and forecast thresholds configured per asset with cited sources.",
               "Boundary, duration, gap, stale-data and unit-mismatch tests. Classes are not safety certification.", ()),
    EngineInfo("infrastructure-risk", "Infrastructure risk engine", "infrastructure_risk", "planned", 6,
               "Ordinal hazard × exposure × vulnerability assessment with explicit abstention.",
               "Not implemented. Scores will be ordinal indices, never presented as probabilities.", ()),
)


def get_engine(engine_id: str) -> EngineInfo | None:
    return next((e for e in ENGINE_REGISTRY if e.id == engine_id), None)
