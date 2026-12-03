"""Versioned Sentinel-1 preprocessing specification shared by training, validation and operational inference.

Why this exists (Phase 4.5 audit, issue FLD-COMPAT): the FLD-001 learned models were trained on Sen1Floods11
chips, which are Google Earth Engine ``COPERNICUS/S1_GRD`` scenes (thermal-noise removal, radiometric calibration,
orthorectification with SRTM-30, converted to dB) — an *ellipsoid-normalised* backscatter. The operational API reads
Microsoft Planetary Computer ``sentinel-1-rtc`` — *terrain-flattened* gamma-naught (Catalyst, PlanetDEM) stored as
linear power with nodata −32768, in UTM. The two differ by a convention-dependent, incidence-angle-dependent offset
(on flat ground γ° ≈ σ° / cos θ, i.e. ≈ +0.6 to +1.6 dB across the IW swath) and by terrain-dependent terms on
slopes. A model fitted to one cannot be applied to the other without evidence that it still works.

Every source product is described by a :class:`SourceSpec` (what the provider has *already* applied, so that no
correction is applied twice), every trained model declares an ``input_schema`` (which source specs and feature
set it accepts), and :func:`check_compatibility` must return no violations before a model is applied. When it does,
the caller abstains or uses a separately validated fallback — it never silently converts.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

import numpy as np

PREPROCESSING_VERSION = "aether-s1-prep/1"
FEATURE_SET = "s1-flood-features/1"      # flood.FEATURES computed by flood.sar_features at native spacing
PLAUSIBLE_DB = (-50.0, 15.0)              # outside this range a backscatter value is treated as invalid


@dataclass(frozen=True)
class SourceSpec:
    id: str
    product: str
    backscatter: str                 # "sigma0_ellipsoid" | "gamma0_terrain_flattened"
    units: str                       # "dB" | "linear_power"
    pixel_spacing_m: float
    crs: str
    nodata: float | None
    applied_by_provider: tuple[str, ...]
    not_applied: tuple[str, ...]
    references: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


SOURCES: dict[str, SourceSpec] = {
    "s1-grd-gee-sigma0-db/1": SourceSpec(
        id="s1-grd-gee-sigma0-db/1", product="Sentinel-1 IW GRD via Google Earth Engine COPERNICUS/S1_GRD (as distributed in Sen1Floods11 S1Hand)",
        backscatter="sigma0_ellipsoid", units="dB", pixel_spacing_m=10.0, crs="EPSG:4326", nodata=None,
        applied_by_provider=("thermal noise removal", "radiometric calibration", "orthorectification (SRTM-30 / ASTER DEM)", "10·log10 to dB"),
        not_applied=("radiometric terrain flattening", "speckle filtering", "border-noise removal (not listed by GEE)"),
        references=("Google Earth Engine catalogue COPERNICUS/S1_GRD", "Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211")),
    "s1-rtc-pc-gamma0-linear/1": SourceSpec(
        id="s1-rtc-pc-gamma0-linear/1", product="Sentinel-1 IW GRD RTC via Microsoft Planetary Computer sentinel-1-rtc (Catalyst)",
        backscatter="gamma0_terrain_flattened", units="linear_power", pixel_spacing_m=10.0, crs="UTM (per item)", nodata=-32768.0,
        applied_by_provider=("radiometric calibration to gamma-naught", "radiometric terrain correction (PlanetDEM)", "orthorectification to UTM"),
        not_applied=("speckle filtering", "conversion to dB"),
        references=("Planetary Computer STAC collection sentinel-1-rtc (licence CC-BY-4.0)",)),
}


@dataclass
class InputDescriptor:
    """What an operational request actually supplies."""
    source_id: str
    bands: tuple[str, ...]
    pixel_spacing_m: float               # effective spacing after any decimation
    preprocessing_version: str = PREPROCESSING_VERSION
    notes: list[str] = field(default_factory=list)


def standardise(arr: np.ndarray, source_id: str) -> np.ndarray:
    """Return backscatter in dB with invalid pixels as NaN, converting units only if the source is linear.
    Applies no radiometric or geometric correction (those are the provider's, see SourceSpec)."""
    spec = SOURCES[source_id]
    x = np.asarray(arr, np.float32).copy()
    if spec.nodata is not None:
        x[x == spec.nodata] = np.nan
    if spec.units == "linear_power":
        with np.errstate(divide="ignore", invalid="ignore"):
            x = np.where(x > 0, 10.0 * np.log10(x), np.nan).astype(np.float32)
    x[(x < PLAUSIBLE_DB[0]) | (x > PLAUSIBLE_DB[1])] = np.nan
    return x


def flat_terrain_sigma0_from_gamma0_db(gamma0_db: np.ndarray, incidence_deg: np.ndarray | float) -> np.ndarray:
    """σ°_ellipsoid ≈ γ° + 10·log10(cos θ) — valid only on flat terrain. Used by experiments to quantify the domain
    shift; it is NOT an operational harmonisation (terrain-flattening cannot be undone without the DEM geometry)."""
    return np.asarray(gamma0_db, np.float32) + 10.0 * np.log10(np.cos(np.deg2rad(incidence_deg))).astype(np.float32)


def model_input_schema(source_ids: list[str], bands: tuple[str, ...] = ("VV", "VH"), feature_set: str = FEATURE_SET,
                       max_pixel_spacing_m: float = 12.0) -> dict[str, Any]:
    for s in source_ids:
        if s not in SOURCES:
            raise ValueError(f"unknown source spec {s}")
    return {"preprocessing_version": PREPROCESSING_VERSION, "accepted_sources": list(source_ids), "bands": list(bands), "units": "dB",
            "feature_set": feature_set, "max_pixel_spacing_m": max_pixel_spacing_m,
            "speckle_filter": "Lee 7×7, ENL 4.4, inside feature computation (never applied by the caller)"}


def check_compatibility(schema: dict[str, Any] | None, inp: InputDescriptor) -> list[str]:
    """Every reason the model must NOT be applied to this input (empty list = compatible)."""
    if not schema:
        return ["model declares no input schema (trained before preprocessing versioning); not applicable operationally"]
    v = []
    if schema.get("preprocessing_version") != inp.preprocessing_version:
        v.append(f"preprocessing version {inp.preprocessing_version} ≠ model's {schema.get('preprocessing_version')}")
    if inp.source_id not in schema.get("accepted_sources", []):
        src = SOURCES.get(inp.source_id)
        acc = [SOURCES[s].backscatter for s in schema.get("accepted_sources", []) if s in SOURCES]
        v.append(f"input source {inp.source_id} ({src.backscatter if src else 'unknown'}) was not part of the model's training/validation "
                 f"domain {schema.get('accepted_sources')} ({', '.join(acc)})")
    missing = [b for b in schema.get("bands", []) if b not in inp.bands]
    if missing:
        v.append(f"missing polarisation(s) {missing}")
    if inp.pixel_spacing_m > float(schema.get("max_pixel_spacing_m", 12.0)):
        v.append(f"effective pixel spacing {inp.pixel_spacing_m:.0f} m exceeds the model's {schema.get('max_pixel_spacing_m')} m "
                 "(decimated inputs change speckle statistics and texture features)")
    return v


def valid_fraction(*arrays: np.ndarray) -> float:
    m = np.ones(np.shape(arrays[0]), bool)
    for a in arrays:
        m &= np.isfinite(a)
    return float(m.mean()) if m.size else 0.0
