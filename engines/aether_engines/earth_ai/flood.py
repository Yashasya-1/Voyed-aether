"""AETHER-FLD-001 — satellite surface-water and flood-extent detection.

Methods (each documented in docs/phase4/PHASE_4_FLOOD_DETECTION_ENGINE.md with references):

Optical (Sentinel-2 reflectance, 0–1)
  NDWI   McFeeters (1996)           (G − NIR) / (G + NIR)                  water if > 0
  MNDWI  Xu (2006)                  (G − SWIR1) / (G + SWIR1)              water if > 0
  AWEInsh Feyisa et al. (2014)      4(G − SWIR1) − (0.25 NIR + 2.75 SWIR2) water if > 0
  AWEIsh Feyisa et al. (2014)       B + 2.5 G − 1.5 (NIR + SWIR1) − 0.25 SWIR2

SAR (Sentinel-1 backscatter, dB)
  Lee (1980) speckle filter; Otsu (1979) and Kittler–Illingworth (1986) minimum-error thresholds;
  bimodality test with Ashman's D (Ashman et al. 1994), D > 2 required;
  split-based tile selection (Martinis et al. 2009; Chini et al. 2017 simplified);
  change detection by log-ratio against a pre-event image (e.g. Twele et al. 2016: Δσ° < −3 dB);
  exclusion masks: HAND > 15 m (Twele et al. 2016), radar shadow/layover (when supplied), permanent water.

Machine-learning baselines (scikit-learn) on per-pixel features with group (event/chip) splits.

What this engine does NOT do
  * It does not infer that every low-backscatter pixel is flood: smooth surfaces (tarmac, sand, dry
    sediment), radar shadow and permanent water also appear dark. Without a pre-event image or a
    permanent-water reference the output is "surface water", not "flood".
  * Flooded vegetation (double bounce raises backscatter) and urban flooding are generally missed.
  * Threshold methods produce no calibrated probability; uncertainty is reported as a threshold
    sensitivity range (area at threshold ± δ), never as a confidence percentage.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.ndimage import uniform_filter

ENGINE = {"id": "AETHER-FLD-001", "version": "0.1.0"}

CLASS_NOT_WATER, CLASS_FLOOD, CLASS_PERMANENT, CLASS_WATER_UNKNOWN, CLASS_EXCLUDED = 0, 1, 2, 3, 255
CLASS_NAMES = {0: "not water", 1: "flood (new water)", 2: "permanent / reference water", 3: "surface water (permanence unknown)", 255: "excluded / no data"}
HAND_EXCLUSION_M = 15.0
CHANGE_DB = -3.0
DB_RANGE = (-40.0, 5.0)
ASHMAN_MIN = 2.0

LIMITATIONS = [
    "Detection is limited to open surface water; flooded vegetation and urban flooding are frequently missed by SAR thresholding.",
    "Low backscatter also occurs on smooth non-water surfaces (sand, tarmac, dry sediment) and in radar shadow; without a pre-event image these can be false detections.",
    "The observation is a snapshot at the satellite acquisition time; peak flood extent may have occurred at another time.",
    "Pixel areas are planimetric; the classification is not a depth or damage estimate.",
    "Threshold uncertainty is a sensitivity range, not a calibrated probability.",
]


# ----------------------------------------------------------------------------- optical
def _nd(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    a, b = a.astype(np.float32), b.astype(np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        d = a + b
        return np.where(np.abs(d) > 1e-9, (a - b) / d, np.nan).astype(np.float32)


def ndwi(green, nir):
    return _nd(green, nir)


def mndwi(green, swir1):
    return _nd(green, swir1)


def awei_nsh(green, nir, swir1, swir2):
    return (4 * (green - swir1) - (0.25 * nir + 2.75 * swir2)).astype(np.float32)


def awei_sh(blue, green, nir, swir1, swir2):
    return (blue + 2.5 * green - 1.5 * (nir + swir1) - 0.25 * swir2).astype(np.float32)


def simple_cloud_screen(blue: np.ndarray, cirrus: np.ndarray | None = None, blue_max: float = 0.2, cirrus_max: float = 0.01) -> np.ndarray:
    """Heuristic cloud flag for Level-1C imagery without a QA band (bright blue or cirrus). Not validated;
    Level-2A scene-classification (SCL) masks are preferred where available."""
    m = blue > blue_max
    if cirrus is not None:
        m |= cirrus > cirrus_max
    return m


# ----------------------------------------------------------------------------- SAR preprocessing
def db_to_linear(db):
    return np.power(10.0, np.asarray(db, np.float32) / 10.0)


def linear_to_db(lin):
    lin = np.asarray(lin, np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(lin > 0, 10.0 * np.log10(lin), np.nan).astype(np.float32)


def lee_filter(db: np.ndarray, size: int = 7, looks: float = 4.4) -> np.ndarray:
    """Lee (1980) adaptive filter applied to linear intensity; returns dB. ``looks`` ≈ ENL of IW GRDH (~4.4).
    NaNs are excluded from local statistics."""
    x = db_to_linear(db)
    valid = np.isfinite(x)
    xz = np.where(valid, x, 0.0)
    w = uniform_filter(valid.astype(np.float32), size)
    with np.errstate(invalid="ignore", divide="ignore"):
        mean = uniform_filter(xz, size) / w
        sq = uniform_filter(xz * xz, size) / w
        var = np.maximum(sq - mean * mean, 0)
        cu2 = 1.0 / looks
        ci2 = var / np.maximum(mean * mean, 1e-12)
        k = np.clip((1 - cu2 / np.maximum(ci2, 1e-12)) / (1 + cu2), 0, 1)
    out = mean + k * (x - mean)
    return np.where(valid, linear_to_db(out), np.nan)


def local_stats(db: np.ndarray, size: int = 5) -> tuple[np.ndarray, np.ndarray]:
    valid = np.isfinite(db)
    x = np.where(valid, db, 0.0).astype(np.float32)
    w = uniform_filter(valid.astype(np.float32), size)
    with np.errstate(invalid="ignore", divide="ignore"):
        m = uniform_filter(x, size) / w
        s = np.sqrt(np.maximum(uniform_filter(x * x, size) / w - m * m, 0))
    return np.where(valid, m, np.nan), np.where(valid, s, np.nan)


# ----------------------------------------------------------------------------- thresholds
def _hist(values: np.ndarray, bins: int = 256, rng: tuple[float, float] = DB_RANGE):
    v = values[np.isfinite(values)]
    v = v[(v >= rng[0]) & (v <= rng[1])]
    h, e = np.histogram(v, bins=bins, range=rng)
    return h.astype(float), 0.5 * (e[1:] + e[:-1]), v


def otsu(values: np.ndarray, bins: int = 256, rng: tuple[float, float] = DB_RANGE) -> float | None:
    h, c, v = _hist(values, bins, rng)
    if v.size < 100:
        return None
    p = h / h.sum()
    w0 = np.cumsum(p)
    m = np.cumsum(p * c)
    mt = m[-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        sb = (mt * w0 - m) ** 2 / (w0 * (1 - w0))
    sb[~np.isfinite(sb)] = -1
    return float(c[int(np.argmax(sb))])


def kittler_illingworth(values: np.ndarray, bins: int = 256, rng: tuple[float, float] = DB_RANGE) -> float | None:
    """Minimum-error thresholding (Kittler & Illingworth 1986) assuming two Gaussian classes."""
    h, c, v = _hist(values, bins, rng)
    if v.size < 100:
        return None
    p = h / h.sum()
    best, t_best = np.inf, None
    P1 = np.cumsum(p)
    M1 = np.cumsum(p * c)
    S1 = np.cumsum(p * c * c)
    Pt, Mt, St = P1[-1], M1[-1], S1[-1]
    for i in range(2, len(c) - 2):
        p1, p2 = P1[i], Pt - P1[i]
        if p1 < 1e-4 or p2 < 1e-4:
            continue
        mu1, mu2 = M1[i] / p1, (Mt - M1[i]) / p2
        v1, v2 = S1[i] / p1 - mu1 ** 2, (St - S1[i]) / p2 - mu2 ** 2
        if v1 <= 1e-6 or v2 <= 1e-6:
            continue
        j = 1 + 2 * (p1 * math.log(math.sqrt(v1)) + p2 * math.log(math.sqrt(v2))) - 2 * (p1 * math.log(p1) + p2 * math.log(p2))
        if j < best:
            best, t_best = j, float(c[i])
    return t_best


def bimodality(values: np.ndarray, threshold: float | None = None, max_samples: int = 20_000, seed: int = 0) -> dict[str, Any]:
    """Ashman's D from a two-component Gaussian mixture fitted to the values (as in Chini et al. 2017).
    Note: computing D from the two sides of a threshold split is NOT a bimodality test — a single Gaussian
    split at its mean already gives D ≈ 2.65 — so the mixture fit is required."""
    from sklearn.mixture import GaussianMixture
    v = values[np.isfinite(values)]
    v = v[(v >= DB_RANGE[0]) & (v <= DB_RANGE[1])] if v.size and v.max() <= DB_RANGE[1] + 1 and v.min() >= DB_RANGE[0] - 1 else v
    if v.size < 100:
        return {"ashman_d": None, "bimodal": False, "reason": "fewer than 100 values"}
    if v.size > max_samples:
        v = np.random.default_rng(seed).choice(v, max_samples, replace=False)
    gm = GaussianMixture(2, random_state=seed, max_iter=200).fit(v.reshape(-1, 1))
    mu = gm.means_.ravel()
    sd = np.sqrt(gm.covariances_.ravel())
    w = gm.weights_.ravel()
    lo, hi = int(np.argmin(mu)), int(np.argmax(mu))
    d = math.sqrt(2) * abs(mu[hi] - mu[lo]) / math.sqrt(sd[lo] ** 2 + sd[hi] ** 2)
    out = {"ashman_d": float(d), "low_mean_db": float(mu[lo]), "high_mean_db": float(mu[hi]), "low_sd": float(sd[lo]), "high_sd": float(sd[hi]),
           "low_fraction": float(w[lo]), "bimodal": bool(d > ASHMAN_MIN and min(w) >= 0.02), "method": "2-component Gaussian mixture"}
    if threshold is not None:
        out["fraction_below_threshold"] = float(np.mean(values[np.isfinite(values)] <= threshold))
    return out


def split_based_threshold(db: np.ndarray, tile: int = 64, method: str = "otsu", min_fraction: float = 0.1, max_tiles: int = 400) -> dict[str, Any]:
    """Simplified hierarchical split-based approach: keep tiles whose histogram is bimodal (Ashman D > 2)
    with a minority class ≥ ``min_fraction``; derive one threshold from the pooled selected pixels."""
    fn = otsu if method == "otsu" else kittler_illingworth
    h, w = db.shape
    sel, n_tiles = [], 0
    for y in range(0, h - tile + 1, tile):
        for x in range(0, w - tile + 1, tile):
            n_tiles += 1
            t = db[y:y + tile, x:x + tile]
            if np.isfinite(t).mean() < 0.8:
                continue
            th = fn(t)
            if th is None:
                continue
            b = bimodality(t, th, max_samples=2000)
            if b["bimodal"] and min_fraction <= b["low_fraction"] <= 1 - min_fraction:
                sel.append(t[np.isfinite(t)])
                if len(sel) >= max_tiles:
                    break
    if not sel:
        return {"threshold_db": None, "tiles_total": n_tiles, "tiles_selected": 0, "reason": "no bimodal tiles with both classes present"}
    pooled = np.concatenate(sel)
    th = fn(pooled)
    return {"threshold_db": th, "tiles_total": n_tiles, "tiles_selected": len(sel), "bimodality": bimodality(pooled, th) if th is not None else None}


# ----------------------------------------------------------------------------- geometry helpers
def pixel_area_m2(transform, shape: tuple[int, int], crs_is_geographic: bool) -> np.ndarray | float:
    """Per-row geodesic cell area for geographic grids (spherical-zone formula on the WGS84 authalic radius),
    or constant |a·e| for projected grids."""
    a, e = abs(transform.a), abs(transform.e)
    if not crs_is_geographic:
        return a * e
    R = 6371007.2
    rows = np.arange(shape[0])
    lat_top = transform.f + transform.e * rows
    lat_bot = lat_top + transform.e
    band = R * R * np.radians(a) * np.abs(np.sin(np.radians(lat_top)) - np.sin(np.radians(lat_bot)))
    return np.repeat(band[:, None], shape[1], axis=1)


def polygons(mask: np.ndarray, transform, crs: str, min_pixels: int = 4, max_features: int = 5000) -> dict[str, Any]:
    """Vectorise a boolean mask (8-connected); drops components smaller than ``min_pixels`` (minimum mapping unit)."""
    from rasterio import features
    from scipy.ndimage import label
    lab, n = label(mask.astype(bool), structure=np.ones((3, 3)))
    if n == 0:
        return {"type": "FeatureCollection", "features": [], "dropped_small_components": 0, "crs": crs}
    sizes = np.bincount(lab.ravel())
    keep = sizes >= min_pixels
    keep[0] = False
    m = keep[lab]
    feats = []
    for geom, val in features.shapes(m.astype(np.uint8), mask=m, transform=transform, connectivity=8):
        if val == 1:
            feats.append({"type": "Feature", "geometry": geom, "properties": {}})
            if len(feats) >= max_features:
                break
    return {"type": "FeatureCollection", "features": feats, "dropped_small_components": int((~keep[1:]).sum()), "crs": crs,
            "truncated": len(feats) >= max_features}


# ----------------------------------------------------------------------------- orchestration
@dataclass
class SarInput:
    vv_db: np.ndarray | None = None
    vh_db: np.ndarray | None = None
    acquired: str | None = None
    orbit: str | None = None


def detect_sar(post: SarInput, pre: SarInput | None = None, band: str = "VH", method: str = "otsu", split_based: bool = True,
               speckle: bool = True, hand_m: np.ndarray | None = None, permanent_water: np.ndarray | None = None,
               shadow_layover: np.ndarray | None = None, sensitivity_db: float = 1.0) -> dict[str, Any]:
    """Classify water/flood from Sentinel-1. Returns class raster + diagnostics. Abstains (status
    'abstained') when the backscatter distribution is not bimodal — a single threshold would then be
    arbitrary."""
    img = post.vh_db if band == "VH" else post.vv_db
    if img is None:
        return {"status": "abstained", "reason": f"{band} band not supplied"}
    img = img.astype(np.float32)
    nodata = ~np.isfinite(img)
    work = lee_filter(img) if speckle else img
    exclusions: dict[str, int] = {"no_data": int(nodata.sum())}
    excl = nodata.copy()
    if hand_m is not None:
        m = np.isfinite(hand_m) & (hand_m > HAND_EXCLUSION_M)
        exclusions["hand_gt_15m"] = int((m & ~excl).sum())
        excl |= m
    if shadow_layover is not None:
        m = shadow_layover.astype(bool)
        exclusions["shadow_layover"] = int((m & ~excl).sum())
        excl |= m
    w_for_th = np.where(excl, np.nan, work)
    if split_based:
        sb = split_based_threshold(w_for_th, method=method)
        th = sb["threshold_db"]
    else:
        sb = None
        th = (otsu if method == "otsu" else kittler_illingworth)(w_for_th)
    if th is None:
        return {"status": "abstained", "reason": (sb or {}).get("reason", "insufficient valid pixels"), "split_based": sb, "exclusions": exclusions}
    bim = bimodality(w_for_th, th)
    if not bim["bimodal"] and not (sb and sb["tiles_selected"] >= 3):
        return {"status": "abstained", "reason": f"backscatter not bimodal (Ashman D={bim['ashman_d']}); a global threshold would be arbitrary",
                "threshold_db": th, "bimodality": bim, "exclusions": exclusions}
    water = (work <= th) & ~excl
    change = None
    cls = np.full(img.shape, CLASS_NOT_WATER, np.uint8)
    if pre is not None and (pre.vh_db if band == "VH" else pre.vv_db) is not None:
        pre_img = (pre.vh_db if band == "VH" else pre.vv_db).astype(np.float32)
        pre_w = lee_filter(pre_img) if speckle else pre_img
        diff = work - pre_w
        pre_water = (pre_w <= th) & np.isfinite(pre_w)
        new = water & (diff <= CHANGE_DB) & ~pre_water
        cls[water & pre_water] = CLASS_PERMANENT
        cls[new] = CLASS_FLOOD
        # dark now, not water before, but the decrease is smaller than the change criterion: water of unknown origin
        cls[water & ~pre_water & ~new] = CLASS_WATER_UNKNOWN
        change = {"method": f"log-ratio ≤ {CHANGE_DB} dB and not water in the pre-event image", "pre_acquired": pre.acquired}
    elif permanent_water is not None:
        pw = permanent_water.astype(bool)
        cls[water & pw] = CLASS_PERMANENT
        cls[water & ~pw] = CLASS_FLOOD
        change = {"method": "water outside the supplied permanent-water reference is labelled flood"}
    else:
        cls[water] = CLASS_WATER_UNKNOWN
    cls[excl] = CLASS_EXCLUDED
    sens = {}
    for d in (-sensitivity_db, sensitivity_db):
        sens[f"{d:+.1f}"] = int(((work <= th + d) & ~excl).sum())
    return {"status": "ok", "engine": ENGINE, "band": band, "method": method, "split_based": sb, "speckle_filter": "Lee 7×7 (ENL 4.4)" if speckle else None,
            "threshold_db": th, "bimodality": bim, "change_detection": change, "exclusions": exclusions, "classes": cls,
            "water_pixels": int(water.sum()), "threshold_sensitivity_pixels": sens,
            "uncertainty": f"Threshold method: no calibrated probability. Sensitivity of water extent to ±{sensitivity_db:.1f} dB threshold change is reported."}


def detect_optical(bands: dict[str, np.ndarray], index: str = "mndwi", threshold: float = 0.0, cloud: np.ndarray | None = None) -> dict[str, Any]:
    """bands: reflectance 0–1 keyed blue/green/red/nir/swir1/swir2."""
    need = {"ndwi": ("green", "nir"), "mndwi": ("green", "swir1"), "awei_nsh": ("green", "nir", "swir1", "swir2"),
            "awei_sh": ("blue", "green", "nir", "swir1", "swir2")}[index]
    missing = [b for b in need if b not in bands]
    if missing:
        return {"status": "abstained", "reason": f"missing bands {missing}"}
    fn = {"ndwi": ndwi, "mndwi": mndwi, "awei_nsh": awei_nsh, "awei_sh": awei_sh}[index]
    idx = fn(*[bands[b] for b in need])
    cls = np.where(idx > threshold, CLASS_WATER_UNKNOWN, CLASS_NOT_WATER).astype(np.uint8)
    excl = ~np.isfinite(idx)
    if cloud is not None:
        excl |= cloud
    cls[excl] = CLASS_EXCLUDED
    return {"status": "ok", "engine": ENGINE, "index": index, "threshold": threshold, "classes": cls, "index_values": idx,
            "cloud_fraction": float(cloud.mean()) if cloud is not None else None}


# ----------------------------------------------------------------------------- ML baselines
FEATURES = ("vv_db", "vh_db", "vv_minus_vh_db", "vv_lee_db", "vh_lee_db", "vh_local_std_db")


def sar_features(vv_db: np.ndarray, vh_db: np.ndarray) -> np.ndarray:
    """(H, W, F) feature stack; NaN where inputs are missing."""
    vvl, vhl = lee_filter(vv_db), lee_filter(vh_db)
    _, vhs = local_stats(vh_db, 5)
    return np.stack([vv_db, vh_db, vv_db - vh_db, vvl, vhl, vhs], axis=-1).astype(np.float32)


def make_classifier(kind: str, seed: int = 0):
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import Pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "logistic":
        return Pipeline([("scale", StandardScaler()), ("clf", LogisticRegression(max_iter=500, C=1.0))])
    if kind == "random_forest":
        return RandomForestClassifier(n_estimators=100, max_depth=14, min_samples_leaf=20, n_jobs=1, random_state=seed)
    if kind == "gradient_boosting":
        return HistGradientBoostingClassifier(max_iter=200, learning_rate=0.1, max_leaf_nodes=31, l2_regularization=1.0, random_state=seed)
    raise ValueError(kind)


def area_summary(cls: np.ndarray, areas: np.ndarray | float) -> dict[str, Any]:
    out = {}
    for k, name in CLASS_NAMES.items():
        m = cls == k
        a = float(np.sum(areas[m])) if np.ndim(areas) else float(m.sum()) * float(areas)
        out[name] = {"pixels": int(m.sum()), "area_km2": round(a / 1e6, 4)}
    return out


def chip_groups(names: Sequence[str]) -> list[str]:
    """Sen1Floods11 naming EVENT_CHIPID_LAYER → event names (the grouping used for leakage-safe splits)."""
    return [n.split("_")[0] for n in names]
