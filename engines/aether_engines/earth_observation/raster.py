"""Reusable raster utilities (CPU, bounded memory).

Formats: GeoTIFF / Cloud-Optimised GeoTIFF (rasterio, including HTTP range reads via GDAL /vsicurl/),
NetCDF and HDF5 (xarray + h5netcdf/netCDF4, h5py), GRIB (cfgrib/ecCodes), Zarr (xarray).

Spectral indices
  NDVI = (NIR − Red) / (NIR + Red)                                   — Rouse et al. (1974)
  NDWI = (Green − NIR) / (Green + NIR)                               — McFeeters (1996)
We use McFeeters' NDWI because the Phase 2 purpose is open surface-water delineation; Gao's (1996) NDWI
(NIR − SWIR)/(NIR + SWIR) measures vegetation liquid-water content, a different quantity. Neither index alone
classifies floods, drought or damage.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

MAX_PIXELS = 4_000_000          # ~2000×2000 per band keeps memory well under 100 MB per float32 band
# Sentinel-2 L2A Scene Classification (SCL): keep vegetation(4), not-vegetated(5), water(6), unclassified(7), snow(11)
SCL_VALID = (4, 5, 6, 7, 11)
SCL_NAMES = {0: "no data", 1: "saturated/defective", 2: "dark area/topographic shadow", 3: "cloud shadow", 4: "vegetation", 5: "not vegetated",
             6: "water", 7: "unclassified", 8: "cloud (medium prob.)", 9: "cloud (high prob.)", 10: "thin cirrus", 11: "snow/ice"}


@dataclass
class Raster:
    data: np.ndarray            # float32, NaN = missing
    transform: Any              # affine.Affine
    crs: str                    # e.g. "EPSG:32644"

    @property
    def shape(self):
        return self.data.shape

    def bounds(self) -> tuple[float, float, float, float]:
        from rasterio.transform import array_bounds
        h, w = self.data.shape[-2:]
        s, w_, n, e = array_bounds(h, w, self.transform)[1], array_bounds(h, w, self.transform)[0], array_bounds(h, w, self.transform)[3], array_bounds(h, w, self.transform)[2]
        return (w_, s, e, n)


# ------------------------------------------------------------------ coordinates
def transform_points(xs, ys, src_crs: str, dst_crs: str) -> tuple[np.ndarray, np.ndarray]:
    from pyproj import Transformer
    t = Transformer.from_crs(src_crs, dst_crs, always_xy=True)
    x, y = t.transform(np.asarray(xs, dtype=float), np.asarray(ys, dtype=float))
    return np.asarray(x), np.asarray(y)


def bbox_to_crs(bbox_lonlat: tuple[float, float, float, float], dst_crs: str) -> tuple[float, float, float, float]:
    from rasterio.warp import transform_bounds
    return transform_bounds("EPSG:4326", dst_crs, *bbox_lonlat, densify_pts=21)


# ------------------------------------------------------------------ metadata & reading
def metadata(path: str) -> dict[str, Any]:
    p = str(path)
    if p.endswith((".nc", ".nc4", ".h5", ".hdf5", ".he5", ".zarr", ".grib", ".grib2", ".grb", ".grb2")):
        ds = open_gridded(p)
        return {"format": _fmt(p), "dims": {k: int(v) for k, v in ds.sizes.items()}, "variables": list(ds.data_vars),
                "coords": list(ds.coords), "attrs": {k: str(v)[:200] for k, v in ds.attrs.items()}}
    import rasterio
    with rasterio.open(p) as src:
        return {"format": "GeoTIFF/COG", "driver": src.driver, "crs": src.crs.to_string() if src.crs else None, "width": src.width,
                "height": src.height, "count": src.count, "dtypes": list(src.dtypes), "nodata": src.nodata, "bounds": list(src.bounds),
                "resolution": list(src.res), "transform": list(src.transform)[:6], "tags": src.tags(), "overviews": src.overviews(1) if src.count else []}


def _fmt(p: str) -> str:
    for ext, f in ((".zarr", "Zarr"), (".nc", "NetCDF"), (".h5", "HDF5"), (".hdf5", "HDF5"), (".he5", "HDF5"), (".grib", "GRIB"), (".grb", "GRIB")):
        if ext in p:
            return f
    return "unknown"


def open_gridded(path: str):
    """Open NetCDF / HDF5 / GRIB / Zarr as an xarray Dataset (lazy)."""
    import xarray as xr
    f = _fmt(path)
    if f == "Zarr":
        return xr.open_zarr(path)
    if f == "GRIB":
        return xr.open_dataset(path, engine="cfgrib", backend_kwargs={"indexpath": ""})
    if f == "HDF5":
        try:
            return xr.open_dataset(path, engine="h5netcdf", phony_dims="sort")
        except Exception:  # noqa: BLE001 — fall back to netCDF4 for HDF-EOS style files
            return xr.open_dataset(path, engine="netcdf4")
    return xr.open_dataset(path)


def read_hdf5_dataset(path: str, name: str) -> np.ndarray:
    import h5py
    with h5py.File(path, "r") as f:
        return np.asarray(f[name][...])


def read_window(path: str, bbox_lonlat: tuple[float, float, float, float], band: int = 1, scale: float | None = None,
                offset: float | None = None, max_pixels: int = MAX_PIXELS) -> Raster:
    """Clip one band to a lon/lat bbox using a windowed (range) read; apply nodata→NaN and scale/offset."""
    import rasterio
    from rasterio.windows import from_bounds
    with rasterio.open(path) as src:
        b = bbox_to_crs(bbox_lonlat, src.crs.to_string())
        win = from_bounds(*b, transform=src.transform).round_offsets().round_lengths()
        win = win.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
        if win.width * win.height > max_pixels:
            raise ValueError(f"requested window {int(win.width)}×{int(win.height)} exceeds the {max_pixels} pixel limit")
        arr = src.read(band, window=win).astype("float32")
        nod = src.nodata
        if nod is not None:
            arr[arr == nod] = np.nan
        if scale is not None:
            arr = arr * scale + (offset or 0.0)
        return Raster(arr, src.window_transform(win), src.crs.to_string())


# ------------------------------------------------------------------ geometry operations
def reproject(r: Raster, dst_crs: str, resolution: float | None = None, resampling: str = "bilinear") -> Raster:
    from rasterio.enums import Resampling
    from rasterio.warp import calculate_default_transform
    from rasterio.warp import reproject as rio_reproject
    h, w = r.data.shape
    west, south, east, north = r.bounds()
    t, dw, dh = calculate_default_transform(r.crs, dst_crs, w, h, west, south, east, north, resolution=resolution)
    if dw * dh > MAX_PIXELS:
        raise ValueError("reprojected raster exceeds pixel limit")
    out = np.full((dh, dw), np.nan, dtype="float32")
    rio_reproject(r.data, out, src_transform=r.transform, src_crs=r.crs, dst_transform=t, dst_crs=dst_crs,
                  resampling=getattr(Resampling, resampling), src_nodata=np.nan, dst_nodata=np.nan)
    return Raster(out, t, dst_crs)


def align_to(r: Raster, ref: Raster, resampling: str = "nearest") -> Raster:
    """Resample r onto ref's grid (e.g. 20 m SCL onto 10 m bands) — spatial alignment."""
    from rasterio.enums import Resampling
    from rasterio.warp import reproject as rio_reproject
    out = np.full(ref.data.shape, np.nan, dtype="float32")
    rio_reproject(r.data, out, src_transform=r.transform, src_crs=r.crs, dst_transform=ref.transform, dst_crs=ref.crs,
                  resampling=getattr(Resampling, resampling), src_nodata=np.nan, dst_nodata=np.nan)
    return Raster(out, ref.transform, ref.crs)


def resample(r: Raster, factor: float, resampling: str = "average") -> Raster:
    """Change resolution by a factor (>1 coarsens)."""
    from affine import Affine
    from rasterio.enums import Resampling
    from rasterio.warp import reproject as rio_reproject
    h, w = r.data.shape
    nh, nw = max(1, int(round(h / factor))), max(1, int(round(w / factor)))
    t = r.transform * Affine.scale(w / nw, h / nh)
    out = np.full((nh, nw), np.nan, dtype="float32")
    rio_reproject(r.data, out, src_transform=r.transform, src_crs=r.crs, dst_transform=t, dst_crs=r.crs,
                  resampling=getattr(Resampling, resampling), src_nodata=np.nan, dst_nodata=np.nan)
    return Raster(out, t, r.crs)


# ------------------------------------------------------------------ quality & indices
def scl_valid_mask(scl: np.ndarray) -> np.ndarray:
    return np.isin(np.nan_to_num(scl, nan=0).astype(int), SCL_VALID)


def scl_summary(scl: np.ndarray) -> dict[str, float]:
    v = np.nan_to_num(scl, nan=0).astype(int).ravel()
    n = v.size or 1
    return {SCL_NAMES.get(k, str(k)): round(100 * float((v == k).sum()) / n, 2) for k in np.unique(v)}


def _norm_diff(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        den = a + b
        out = np.where(np.abs(den) > 1e-6, (a - b) / den, np.nan)
    return np.clip(out, -1, 1).astype("float32")


def ndvi(nir: np.ndarray, red: np.ndarray) -> np.ndarray:
    return _norm_diff(nir, red)


def ndwi_mcfeeters(green: np.ndarray, nir: np.ndarray) -> np.ndarray:
    return _norm_diff(green, nir)


def index_stats(arr: np.ndarray) -> dict[str, Any]:
    v = arr[np.isfinite(arr)]
    n = arr.size
    out = {"pixels": int(n), "valid_pixels": int(v.size), "missing_pct": round(100 * (1 - v.size / n), 2) if n else None}
    if v.size:
        out |= {"min": float(v.min()), "max": float(v.max()), "mean": float(v.mean()), "median": float(np.median(v)),
                "p10": float(np.percentile(v, 10)), "p90": float(np.percentile(v, 90))}
    return out


# ------------------------------------------------------------------ outputs
_CMAPS = {
    "ndvi": [(-1.0, (40, 70, 140)), (0.0, (190, 180, 150)), (0.2, (210, 200, 110)), (0.4, (120, 170, 70)), (0.7, (30, 110, 40)), (1.0, (10, 60, 20))],
    "ndwi": [(-1.0, (150, 110, 70)), (-0.2, (220, 210, 180)), (0.0, (180, 210, 230)), (0.3, (60, 130, 200)), (1.0, (10, 40, 120))],
}


def colorize(arr: np.ndarray, cmap: str) -> np.ndarray:
    stops = _CMAPS[cmap]
    xs = np.array([s[0] for s in stops])
    rgba = np.zeros((*arr.shape, 4), dtype="uint8")
    valid = np.isfinite(arr)
    for c in range(3):
        rgba[..., c] = np.interp(np.nan_to_num(arr, nan=0), xs, [s[1][c] for s in stops]).astype("uint8")
    rgba[..., 3] = np.where(valid, 230, 0)
    return rgba


def write_geotiff(r: Raster, path: str, description: str = "") -> None:
    import rasterio
    with rasterio.open(path, "w", driver="GTiff", height=r.data.shape[0], width=r.data.shape[1], count=1, dtype="float32",
                       crs=r.crs, transform=r.transform, nodata=np.nan, compress="deflate", tiled=True) as dst:
        dst.write(r.data, 1)
        dst.update_tags(description=description)


def write_png(rgba: np.ndarray, path: str) -> None:
    import rasterio
    h, w, _ = rgba.shape
    with rasterio.open(path, "w", driver="PNG", height=h, width=w, count=4, dtype="uint8") as dst:
        for i in range(4):
            dst.write(rgba[..., i], i + 1)


def process_s2_indices(item: dict, bbox_lonlat: tuple[float, float, float, float], out_dir: str, max_pixels: int = MAX_PIXELS) -> dict[str, Any]:
    """Sentinel-2 L2A → cloud-masked NDVI and NDWI for a small bbox. `item` is an EarthSearchAdapter item
    (asset hrefs may be HTTPS COG URLs or local paths). Writes GeoTIFF + PNG (EPSG:4326) and returns metadata."""
    a = item["assets"]

    def band(name):
        return read_window(a[name]["href"], bbox_lonlat, scale=a[name].get("scale") or 1e-4, offset=a[name].get("offset") or 0.0, max_pixels=max_pixels)
    red, green, nir = band("red"), band("green"), band("nir")
    scl_r = read_window(a["scl"]["href"], bbox_lonlat, max_pixels=max_pixels) if a.get("scl", {}).get("href") else None
    valid = np.isfinite(red.data) & np.isfinite(nir.data) & np.isfinite(green.data)
    quality: dict[str, Any] = {}
    if scl_r is not None:
        scl = align_to(scl_r, red, "nearest").data
        valid &= scl_valid_mask(scl)
        quality["scl_class_pct"] = scl_summary(scl)
    else:
        quality["scl"] = "not available — no cloud masking applied"
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    results = {}
    for name, arr in (("ndvi", ndvi(nir.data, red.data)), ("ndwi", ndwi_mcfeeters(green.data, nir.data))):
        arr = np.where(valid, arr, np.nan).astype("float32")
        r4326 = reproject(Raster(arr, red.transform, red.crs), "EPSG:4326", resampling="bilinear")
        tif, png = out / f"{item['id']}_{name}.tif", out / f"{item['id']}_{name}.png"
        write_geotiff(r4326, str(tif), f"{name.upper()} from {item['id']}")
        write_png(colorize(r4326.data, name), str(png))
        results[name] = {"stats": index_stats(arr), "geotiff": tif.name, "png": png.name, "bounds_lonlat": list(r4326.bounds()),
                         "shape": list(r4326.data.shape)}
    meta = {"item_id": item["id"], "datetime": item.get("datetime"), "cloud_cover_scene_pct": item.get("cloud_cover"), "native_crs": red.crs,
            "native_resolution_m": abs(red.transform.a), "bbox_lonlat": list(bbox_lonlat), "quality": quality, "results": results,
            "definitions": {"ndvi": "(NIR − Red)/(NIR + Red), Rouse et al. 1974", "ndwi": "(Green − NIR)/(Green + NIR), McFeeters 1996 (open water)"},
            "kind": "satellite_derived",
            "limitations": ["Indices alone do not classify floods, drought or damage.", "SCL cloud mask misses some thin cloud and shadow.",
                            "Reflectance scale/offset taken from the STAC item (processing baseline ≥ 04.00 applies a −0.1 offset)."]}
    (out / f"{item['id']}_meta.json").write_text(json.dumps(meta, indent=2))
    return meta


_ = math
