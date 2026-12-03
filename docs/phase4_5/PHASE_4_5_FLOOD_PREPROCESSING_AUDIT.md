# Phase 4.5 — Flood Preprocessing Audit

## Question

Why could the best-performing flood model (logistic regression, event-holdout test IoU 0.566) not be used by the API?

## The two Sentinel-1 products

| Property | Training data: Sen1Floods11 S1Hand | Operational input: API |
|---|---|---|
| Product | Google Earth Engine `COPERNICUS/S1_GRD` | Microsoft Planetary Computer `sentinel-1-rtc` |
| Backscatter convention | σ° normalised to the ellipsoid | γ°, terrain-flattened |
| Units | dB | linear power |
| Nodata | none (masked) | −32768 |
| Grid | EPSG:4326, about 10 m | UTM, 10 m |
| Applied by provider | thermal-noise removal, calibration, orthorectification with SRTM-30, conversion to dB | calibration and radiometric terrain correction (RTC) |

On flat ground γ° ≈ σ° / cos θ. Across the IW swath (θ ≈ 30–46°) that is an offset of about **+0.6 to +1.6 dB**. On slopes the terrain-flattening term varies further. A model trained on one convention and applied to the other would shift every decision boundary.

The specification is in `engines/aether_engines/earth_ai/s1_preprocessing.py` (`PREPROCESSING_VERSION = "aether-s1-prep/1"`). Each source is described by a `SourceSpec` that lists what its provider has already applied, so that no correction is applied twice.

## Other differences found

| # | Difference | Effect | Decision |
|---|---|---|---|
| 1 | Units and convention (above) | Offset of about 1 dB, terrain-dependent | No silent conversion. The model declares its source, and inputs from any other source are refused. |
| 2 | Pixel spacing: the API decimates large areas | Speckle statistics and texture features change | `max_pixel_spacing_m = 12` in the model schema |
| 3 | Lee filter window and order | Identical code path (`flood.sar_features`) for training and inference | Kept shared, and versioned under `FEATURE_SET = "s1-flood-features/1"` |
| 4 | Permanent water | Training labels include it; the API masks JRC permanent water separately | Flood-only IoU is reported, not optimised |
| 5 | Nodata | GRD chips have masked pixels; RTC uses −32768 | `standardise()` maps both to NaN; `valid_fraction()` gates usage |

## Outcome

The domain shift is real and documented. The fix is not to convert, but to (a) refuse incompatible inputs, and (b) train and evaluate candidates in the operational RTC domain (`scripts/experiments/fld001_v2.py`). Part (b) is implemented but has **not yet been executed**, because it needs Planetary Computer access from the GitHub runner (see `PHASE_4_5_FLOOD_MODEL_EXPERIMENTS.md`).
