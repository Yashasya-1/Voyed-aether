"""Infrastructure exposure to Phase 4 hazards (observed hazard footprints and forecast conditions).

Exposure is a spatial/temporal coincidence of an asset with a hazard. It is not damage, failure or loss:
the vulnerability and consequence engine is Phase 6.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from ..geospatial import geo001
from ..thresholds import thr001

ENGINE = {"id": "AETHER-EXP-H01", "version": "0.1.0"}
DISCLAIMER = ("Exposure indicates that an asset coincides in space and time with a detected or forecast hazard. It does not "
              "establish damage, failure or loss; those require validated vulnerability information (Phase 6).")


def footprint_exposure(asset_id: str, asset_name: str, asset_geom: BaseGeometry, hazard: dict[str, Any], near_radius_m: float = 5_000) -> dict[str, Any]:
    """hazard: {hazard_type, features (GeoJSON FeatureCollection in EPSG:4326), observed_at, source, method, kind}."""
    feats = hazard.get("features", {}).get("features", [])
    if not feats:
        return {"asset_id": asset_id, "asset_name": asset_name, "hazard_type": hazard.get("hazard_type"), "status": "no_hazard_geometry",
                "exposed": False, "disclaimer": DISCLAIMER}
    hz = unary_union([shape(f["geometry"]) for f in feats])
    ov = geo001.overlap(asset_geom, hz)
    rp = asset_geom.representative_point()
    dist = 0.0 if ov["intersects"] else geo001.distance_to_geometry_m(rp.x, rp.y, hz)
    if not ov["intersects"] and asset_geom.geom_type != "Point":
        # nearest distance from the whole asset (sampled) rather than its representative point
        pts = geo001.sample_points(asset_geom, spacing_m=1_000, max_points=50)
        dist = min(geo001.distance_to_geometry_m(x, y, hz) for x, y in pts)
    status = "intersects" if ov["intersects"] else ("within_radius" if dist <= near_radius_m else "not_exposed")
    return {"engine": ENGINE, "asset_id": asset_id, "asset_name": asset_name, "hazard_type": hazard.get("hazard_type"),
            "observation_kind": hazard.get("kind", "observed"), "observed_at": hazard.get("observed_at"), "source": hazard.get("source"),
            "method": hazard.get("method"), "status": status, "exposed": status != "not_exposed", "overlap": ov,
            "distance_m": round(dist, 1), "near_radius_m": near_radius_m, "disclaimer": DISCLAIMER,
            "cannot_determine": ["water depth or flow velocity at the asset", "duration of inundation beyond the observation time",
                                 "damage or functional impact"]}


def forecast_exposure(asset_id: str, asset_name: str, thresholds: Sequence[thr001.Threshold], series: dict[str, thr001.SeriesInput],
                      issue_time: datetime | None, now: datetime) -> dict[str, Any]:
    """Forecast threshold exceedance with arrival (first exceedance) time, duration and lead time.
    Uncertainty: deterministic NWP — reported as such unless ensemble information is attached by the caller."""
    ev = thr001.evaluate(thresholds, series, now)
    fc = [r for r in ev["results"] if r["data_part"] == "forecast"]
    arrival = sorted([r["first_exceedance"] for r in fc if r["first_exceedance"]])
    return {"engine": ENGINE, "asset_id": asset_id, "asset_name": asset_name, "issue_time": issue_time.isoformat() if issue_time else None,
            "evaluated_at": now.isoformat(), "overall": ev["overall"], "results": ev["results"],
            "potential_arrival_time": arrival[0] if arrival else None,
            "expected_exposure_duration_minutes": max((r["exceedance_duration_minutes"] or 0 for r in fc), default=None) if fc else None,
            "uncertainty": {"type": "none", "note": "Deterministic model forecast: no calibrated uncertainty. Forecast skill decreases with lead time."},
            "disclaimer": DISCLAIMER, "threshold_disclaimer": ev["disclaimer"]}


def point_hazard_proximity(asset_id: str, asset_name: str, asset_geom: BaseGeometry, points: Sequence[tuple[float, float, dict]], radius_m: float,
                           hazard_type: str) -> dict[str, Any]:
    near = geo001.proximity(asset_geom, points, radius_m)
    return {"engine": ENGINE, "asset_id": asset_id, "asset_name": asset_name, "hazard_type": hazard_type, "radius_m": radius_m,
            "count_within_radius": len(near), "nearest": near[:20], "exposed": bool(near), "disclaimer": DISCLAIMER}
