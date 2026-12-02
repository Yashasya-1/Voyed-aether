# Phase 2 — Earth Observation Engine

Code: `engines/aether_engines/earth_observation/raster.py`, `engines/aether_ingest/adapters/earth_observation.py`. Tests: `engines/tests/test_raster.py` (10 tests, synthetic rasters created in the test — labelled as such).

## 1. Integrated

| Capability | Status | Notes |
|---|---|---|
| Sentinel-2 L2A scene search (Earth Search STAC v1) | Implemented, offline-tested | bbox ≤ 4 deg², date range ≤ 120 days, cloud filter, returns asset hrefs and scale/offset |
| Sentinel-2 NDVI / NDWI for a small AOI | Implemented, offline-tested | AOI ≤ 0.04 deg² (~20 × 20 km) per job; windowed COG reads only |
| FIRMS VIIRS/MODIS active fires | Implemented, offline-tested | Needs `FIRMS_MAP_KEY`; area ≤ 10 days |
| Raster formats | GeoTIFF/COG (rasterio), NetCDF (xarray+h5netcdf), GRIB2 (cfgrib/eccodes), HDF5 (h5py), Zarr (xarray+zarr) | `open_gridded()` dispatch by extension; each format has a round-trip test |
| Clip / reproject / align / resample | Implemented | `read_window`, `reproject`, `align_to`, `resample` |
| Outputs | GeoTIFF (float32, nodata NaN, EPSG:4326), PNG preview, `meta.json` | Copernicus attribution embedded |

**Not integrated:** Sentinel-1 SAR, MODIS/VIIRS surface reflectance and LST (Earthdata Login), GPM IMERG (Earthdata), geostationary imagery (Himawari/INSAT/GOES). See catalogue §2.

## 2. Index definitions

- **NDVI** (Rouse et al., 1974): `NDVI = (NIR − Red) / (NIR + Red)`, Sentinel-2 bands B08 (842 nm, 10 m) and B04 (665 nm, 10 m).
- **NDWI — McFeeters (1996)**: `NDWI = (Green − NIR) / (Green + NIR)`, bands B03 (560 nm) and B08. Chosen because the Phase 2 use case is **open surface water** delineation. It is *not* Gao's (1996) NDWI `(NIR − SWIR)/(NIR + SWIR)`, which measures vegetation liquid water content; the API, UI and metadata name the variant explicitly ("NDWI (McFeeters)").
- Denominator |a+b| ≤ 1e-6 → NaN; output clipped to [−1, 1].

## 3. Radiometric and quality handling

1. Reflectance = DN × scale + offset taken from the STAC `raster:bands` metadata of each asset (Earth Search v1 provides scale 0.0001, offset −0.1 for processing baseline ≥ 04.00). Hard-coding the offset would bias indices for older scenes, so it is never hard-coded.
2. Scene Classification Layer (SCL, 20 m) is resampled (nearest) to the 10 m grid. Valid classes: 4 vegetation, 5 bare soil, 6 water, 7 unclassified, 11 snow/ice. Masked: 0 no data, 1 saturated/defective, 2 dark/topographic shadow, 3 cloud shadow, 8/9 cloud medium/high probability, 10 thin cirrus.
3. Per-class SCL percentages and `missing_pct` are reported with every result. Edge pixels outside SCL coverage are masked (documented in tests).
4. Pixel budget: `MAX_PIXELS = 4,000,000` per band; requests beyond it are refused rather than silently downsampled.

## 4. Scientific assumptions & limitations

- L2A (Sen2Cor) atmospheric correction is accepted as provided; no BRDF/topographic correction.
- SCL is a heuristic classifier; thin cloud and haze over Indian plains in pre-monsoon conditions are known to leak. Users see the class table.
- NDVI thresholds for "vegetation" vs "bare" are not applied — the engine reports distributions, not land-cover classes.
- FIRMS points are *thermal anomalies*, not confirmed fires; confidence is passed through as the provider's categorical field, never converted to a percentage.

## 5. Validation status

Offline: index arithmetic, masking, scale/offset application, reprojection bounds, and format readers verified against constructed rasters with known answers. **Real-scene validation (Demo B) is pending network access** — it checks bbox alignment, value range, cloud-mask application and valid-pixel fraction on a live Sentinel-2 scene over Jabalpur.
