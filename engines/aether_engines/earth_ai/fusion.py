"""AETHER-FUS-001 — multimodal data fusion with explicit resolution, time and provenance handling.

Alignment rules
  * Finer → coarser target: aggregate (mean for continuous, fraction for binary, mode for categorical).
  * Coarser → finer target: nearest-neighbour replication **with the layer's native resolution recorded as
    its effective resolution**. Smooth interpolation (bilinear/cubic) of coarse meteorological fields onto
    fine satellite grids is refused by default because it implies spatial detail that does not exist.
  * Temporal alignment selects, per layer, the acquisition/valid time nearest the target time within a
    tolerance; |Δt| and data latency are recorded; out-of-tolerance layers are excluded and reported.
Fusion modes
  * feature-level: an aligned stack with per-layer masks and an effective-resolution map;
  * decision-level: AND / OR / majority of binary detections, with an agreement/disagreement map;
  * Bayesian (naive, conditionally independent sources) only when every source has validated POD and
    POFD — otherwise refused.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

import numpy as np

ENGINE = {"id": "AETHER-FUS-001", "version": "0.1.0"}
KINDS = ("observed", "satellite_derived", "model_output", "forecast", "reanalysis", "static", "derived")


@dataclass
class Grid:
    west: float
    south: float
    east: float
    north: float
    resolution_deg: float
    crs: str = "EPSG:4326"

    @property
    def shape(self) -> tuple[int, int]:
        return (int(round((self.north - self.south) / self.resolution_deg)), int(round((self.east - self.west) / self.resolution_deg)))

    @property
    def transform(self):
        from rasterio.transform import from_origin
        return from_origin(self.west, self.north, self.resolution_deg, self.resolution_deg)

    @property
    def resolution_m(self) -> float:
        lat = 0.5 * (self.south + self.north)
        return self.resolution_deg * 111_320 * math.sqrt(max(math.cos(math.radians(lat)), 1e-6))


@dataclass
class Layer:
    name: str
    data: np.ndarray
    transform: Any
    crs: str
    native_resolution_m: float
    time: datetime | None
    kind: str
    provenance: dict[str, Any]
    value_type: str = "continuous"          # continuous | binary | categorical
    latency_h: float | None = None
    nodata: float | None = None

    def __post_init__(self):
        if self.kind not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        if self.value_type not in ("continuous", "binary", "categorical"):
            raise ValueError("value_type must be continuous, binary or categorical")


@dataclass
class Aligned:
    name: str
    data: np.ndarray
    effective_resolution_m: float
    method: str
    time: datetime | None
    time_offset_h: float | None
    kind: str
    provenance: dict[str, Any]
    warnings: list[str] = field(default_factory=list)


def align(layer: Layer, grid: Grid, allow_interpolation: bool = False) -> Aligned:
    from rasterio.warp import Resampling, reproject
    coarser = layer.native_resolution_m > grid.resolution_m * 1.01
    warnings = []
    if coarser:
        method = "bilinear" if (allow_interpolation and layer.value_type == "continuous") else "nearest"
        if method == "bilinear":
            warnings.append("bilinear interpolation of a coarser layer was explicitly requested; values are smoothed, not finer-scale information")
        eff = layer.native_resolution_m
    else:
        method = {"continuous": "average", "binary": "average", "categorical": "mode"}[layer.value_type]
        eff = grid.resolution_m
    dst = np.full(grid.shape, np.nan, np.float32)
    src = layer.data.astype(np.float32)
    if layer.nodata is not None:
        src = np.where(src == layer.nodata, np.nan, src)
    reproject(src, dst, src_transform=layer.transform, src_crs=layer.crs, dst_transform=grid.transform, dst_crs=grid.crs,
              resampling=getattr(Resampling, method), src_nodata=np.nan, dst_nodata=np.nan)
    if layer.value_type == "binary" and not coarser:
        method = "fraction (average of 0/1)"
    if coarser:
        warnings.append(f"native resolution ≈{layer.native_resolution_m:.0f} m is coarser than the {grid.resolution_m:.0f} m grid; "
                        "values are replicated, effective resolution unchanged")
    return Aligned(layer.name, dst, eff, method, layer.time, None, layer.kind, layer.provenance, warnings)


def temporal_select(candidates: list[Layer], target: datetime, tolerance: timedelta) -> tuple[Layer | None, dict[str, Any]]:
    timed = [c for c in candidates if c.time is not None]
    if not timed:
        static = [c for c in candidates if c.kind == "static"]
        return (static[0], {"selected": static[0].name, "offset_h": None, "note": "static layer"}) if static else (None, {"selected": None, "reason": "no timed candidates"})
    best = min(timed, key=lambda c: abs((c.time - target).total_seconds()))
    off = (best.time - target).total_seconds() / 3600
    if abs(off) * 3600 > tolerance.total_seconds():
        return None, {"selected": None, "nearest_offset_h": round(off, 2), "reason": f"nearest acquisition is {off:+.1f} h from target (tolerance ±{tolerance.total_seconds() / 3600:.1f} h)"}
    return best, {"selected": best.name, "offset_h": round(off, 2), "latency_h": best.latency_h}


def feature_stack(layers: dict[str, list[Layer]], grid: Grid, target: datetime, tolerance: timedelta) -> dict[str, Any]:
    """layers: variable → candidate layers (different acquisition times). Returns aligned stack + audit."""
    aligned, audit, excluded = [], {}, {}
    for var, cands in layers.items():
        sel, info = temporal_select(cands, target, tolerance)
        if sel is None:
            excluded[var] = info
            continue
        a = align(sel, grid)
        a.time_offset_h = info.get("offset_h")
        aligned.append(a)
        audit[var] = {**info, "method": a.method, "effective_resolution_m": round(a.effective_resolution_m, 1), "kind": a.kind,
                      "provenance": a.provenance, "warnings": a.warnings}
    stack = np.stack([a.data for a in aligned], -1) if aligned else np.zeros(grid.shape + (0,), np.float32)
    eff = max((a.effective_resolution_m for a in aligned), default=None)
    return {"engine": ENGINE, "grid": grid.__dict__ | {"shape": grid.shape, "resolution_m": round(grid.resolution_m, 1)},
            "target_time": target.isoformat(), "variables": [a.name for a in aligned], "stack": stack, "audit": audit, "excluded": excluded,
            "valid_fraction": {a.name: float(np.isfinite(a.data).mean()) for a in aligned},
            "coarsest_effective_resolution_m": None if eff is None else round(eff, 1),
            "statement": ("Products derived from this stack must not be presented at a finer spatial precision than the coarsest "
                          f"contributing layer (≈{eff:.0f} m)." if eff else "No layers aligned.")}


def decision_fusion(detections: dict[str, np.ndarray], rule: str = "majority") -> dict[str, Any]:
    """Binary detections (1/0, NaN = no observation) from different sources on the same grid."""
    names = list(detections)
    arr = np.stack([detections[n].astype(float) for n in names], -1)
    obs = np.isfinite(arr)
    n_obs = obs.sum(-1)
    votes = np.nansum(arr, -1)
    if rule == "and":
        out = np.where(n_obs > 0, (votes == n_obs).astype(float), np.nan)
    elif rule == "or":
        out = np.where(n_obs > 0, (votes > 0).astype(float), np.nan)
    elif rule == "majority":
        out = np.where(n_obs > 0, (votes > n_obs / 2).astype(float), np.nan)
        out[(n_obs > 0) & (votes == n_obs / 2)] = np.nan   # ties are left undecided, not resolved arbitrarily
    else:
        raise ValueError("rule must be and | or | majority")
    disagreement = (n_obs >= 2) & (votes > 0) & (votes < n_obs)
    return {"rule": rule, "fused": out, "n_sources_observing": n_obs, "disagreement": disagreement,
            "disagreement_fraction": float(disagreement.sum() / max(1, (n_obs >= 2).sum())), "sources": names}


def bayesian_fusion(detections: dict[str, np.ndarray], skill: dict[str, dict[str, float]], prior: float) -> dict[str, Any]:
    """Naive-Bayes posterior P(event | detections) assuming conditional independence. Requires validated
    POD and POFD for every source (from an evaluation record) and a documented prior; refuses otherwise."""
    missing = [n for n in detections if not skill.get(n) or skill[n].get("pod") is None or skill[n].get("pofd") is None]
    if missing:
        return {"status": "refused", "reason": f"no validated POD/POFD for {missing}; Bayesian fusion would invent likelihoods"}
    if not 0 < prior < 1:
        return {"status": "refused", "reason": "prior must be in (0, 1) and documented"}
    logit = np.full(next(iter(detections.values())).shape, math.log(prior / (1 - prior)))
    for n, d in detections.items():
        pod, pofd = min(max(skill[n]["pod"], 1e-3), 1 - 1e-3), min(max(skill[n]["pofd"], 1e-3), 1 - 1e-3)
        lr_pos, lr_neg = math.log(pod / pofd), math.log((1 - pod) / (1 - pofd))
        logit = np.where(np.isfinite(d), logit + np.where(d > 0.5, lr_pos, lr_neg), logit)
    post = 1 / (1 + np.exp(-logit))
    return {"status": "ok", "posterior": post, "assumption": "conditional independence of sources given the true state (often violated, e.g. two optical sensors under the same cloud)",
            "inputs": {n: skill[n] for n in detections}, "prior": prior}
