# Phase 4 demonstrations — 20261203T033726Z

| Demo | Title | Status |
|---|---|---|
| A | Satellite flood detection vs independent reference | **PASS** |
| B | Atmospheric forecast post-processing vs observations | **BLOCKED** |
| C | Infrastructure flood exposure (real detected water × registered-asset geometry) | **PASS** |
| D | Forecast infrastructure exposure | **PASS** |
| E | Multimodal fusion and alignment (real S1 + S2) | **PARTIAL** |
| F | Historical event reconstruction (Spain DANA floods, 17 Sept 2019) | **PARTIAL** |
| G | Model comparison (threshold baselines vs ML) | **PASS** |
| H | Model abstention | **PASS** |
| I | Complete web application workflow | **PARTIAL** |
| J | Security (organisation isolation of analyses, hazards, forecasts, exposure, configurations) | **PASS** |

## A — Satellite flood detection vs independent reference — PASS

```json
{
 "run": "experiments/runs/20261203T033728Z_fld001_sample",
 "exit_code": 0,
 "split_based_otsu_vh": {
  "iou": 0.5826019650191633,
  "f1": 0.7362583617316673,
  "precision": 0.8225724005428939,
  "recall": 0.6663382594417078,
  "far": 0.1774275994571061,
  "area_error_relative": -0.1899389794784818
 },
 "all_methods_iou": {
  "sar_otsu_vh_raw": null,
  "sar_otsu_vh_lee": 0.5938117102601068,
  "sar_ki_vh_lee": 0.5321502498450829,
  "sar_otsu_vv_lee": 0.5898902132610498,
  "sar_splitbased_otsu_vh_lee": 0.5826019650191633,
  "optical_ndwi_toa": 0.6786283144383023,
  "optical_mndwi_toa": 0.614581573401389,
  "optical_awei_nsh_toa": 0.7173455520679246,
  "optical_awei_sh_toa": 0.7118158352209872
 },
 "raw_vh_status": "abstained",
 "full_event_holdout": {
  "run": "experiments/runs/20261203T033734Z_fld001_full",
  "selected_on_validation": "sar_otsu_vh_raw",
  "test": {
   "n_chips": 14,
   "abstained_chips": 69,
   "tp": 1048508,
   "fp": 267956,
   "fn": 103034,
   "tn": 1204949,
   "iou": 0.7386470428278166,
   "precision": 0.7964577838816709,
   "recall": 0.9105251914389575,
   "far": 0.2035422161183291,
   "area_error_km2": 14.784610099288495,
   "reference_area_km2": 105.03092503353953,
   "f1": 0.8496802682003205,
   "iou_95ci_chip_bootstrap": [
    0.6235203975752887,
    0.8134969583816223
   ]
  },
  "test_all_methods_iou": {
   "sar_otsu_vh_raw": 0.7386470428278166,
   "sar_otsu_vh_lee": 0.5328532513725186,
   "sar_ki_vh_lee": 0.4181967396257568,
   "sar_otsu_vv_lee": 0.5662142499133365,
   "sar_splitbased_otsu_vh_lee": 0.2998463833548051,
   "ml_logistic": 0.5657556996333103,
   "ml_random_forest": 0.5385518229231533,
   "ml_gradient_boosting": 0.5400135522675632
  }
 }
}
```
* Real Sentinel-1 data and an independent hand label; the sample is ONE 512×512 chip from ONE event — no generalisation claim.
* Full 446-chip event-holdout evaluation: executed

## B — Atmospheric forecast post-processing vs observations — BLOCKED

```json
{
 "exit_code": 2,
 "log_tail": " response '301 Moved Permanently' for url 'https://www.ncei.noaa.gov/pub/data/noaa/isd-lite/2024/423480-99999-2024.gz'\\nRedirect location: 'https://noaa-isd-pds.s3.amazonaws.com/index.html#isd-lite/'\\nFor more information check: https://developer.mozilla.org/en-US/docs/Web/HTT\",\n  \"VOBL\": \"HTTPStatusError: Redirect response '301 Moved Permanently' for url 'https://www.ncei.noaa.gov/pub/data/noaa/isd-lite/2024/427056-99999-2024.gz'\\nRedirect location: 'https://noaa-isd-pds.s3.amazonaws.com/index.html#isd-lite/'\\nFor more information check: https://developer.mozilla.org/en-US/docs/Web/HTT\"\n }\n}\n"
}
```
* Needs previous-runs-api.open-meteo.com and www.ncei.noaa.gov.

## C — Infrastructure flood exposure (real detected water × registered-asset geometry) — PASS

```json
{
 "polygons": 117,
 "road": {
  "status": "intersects",
  "distance_m": 0.0,
  "overlap_fraction": 0.2559351126913978,
  "exposed_length_m": 1189.7080234015164
 },
 "facility": {
  "status": "within_radius",
  "distance_m": 500.6
 }
}
```
* Water polygons are real FLD-001 output; the asset geometries are hypothetical demonstration geometries, not real infrastructure.
* The API path (flood_detection job → hazard_events → infrastructure_exposure_predictions) is exercised in services/api tests with simulated rasters.

## D — Forecast infrastructure exposure — PASS

```json
{
 "overall": "threshold_exceeded",
 "arrival": "2026-12-06T07:00:00+00:00",
 "duration_min": 300.0,
 "uncertainty": {
  "type": "none",
  "note": "Deterministic model forecast: no calibrated uncertainty. Forecast skill decreases with lead time."
 }
}
```
* Threshold derived from the forecast for demonstration only; deterministic NWP — no calibrated uncertainty.

## E — Multimodal fusion and alignment (real S1 + S2) — PARTIAL

```json
{
 "grid_resolution_m": 49.4,
 "audit": {
  "s1_water": {
   "offset_h": 0.0,
   "method": "fraction (average of 0/1)",
   "effective_resolution_m": 49.4
  },
  "s2_water": {
   "offset_h": 28.0,
   "method": "fraction (average of 0/1)",
   "effective_resolution_m": 49.4
  }
 },
 "disagreement_fraction": 0.24578125,
 "fused_and_iou_vs_label": 0.597452229299363
}
```
* Spatial and temporal alignment of two real satellite sources (28 h apart) on a common 0.0005° grid with fraction aggregation.
* Meteorological (NWP) and terrain layers require network access here; the API data_fusion job adds them when reachable.

## F — Historical event reconstruction (Spain DANA floods, 17 Sept 2019) — PARTIAL

```json
{
 "s1_date": "2019-09-17",
 "s2_reference_date": "2019-09-18",
 "reference": "Sen1Floods11 hand label (from Sentinel-2)",
 "iou": 0.5826019650191633,
 "area_error_relative": -0.1899389794784818
}
```
* Single chip of the event; Kerala 2018 / Assam 2022 / Pakistan 2022 reconstructions need Planetary Computer access (blocked here).

## G — Model comparison (threshold baselines vs ML) — PASS

```json
{
 "within_scene_block_iou": {
  "logistic": 0.6325035384231121,
  "random_forest": 0.623565965583174,
  "gradient_boosting": 0.6056360078277887,
  "sar_otsu_vh_lee": 0.6125855762918503,
  "sar_splitbased_otsu_vh_lee": 0.5958449552755603
 },
 "best_within_scene": "logistic",
 "event_holdout": {
  "run": "experiments/runs/20261203T033734Z_fld001_full",
  "selected_on_validation": "sar_otsu_vh_raw",
  "test": {
   "n_chips": 14,
   "abstained_chips": 69,
   "tp": 1048508,
   "fp": 267956,
   "fn": 103034,
   "tn": 1204949,
   "iou": 0.7386470428278166,
   "precision": 0.7964577838816709,
   "recall": 0.9105251914389575,
   "far": 0.2035422161183291,
   "area_error_km2": 14.784610099288495,
   "reference_area_km2": 105.03092503353953,
   "f1": 0.8496802682003205,
   "iou_95ci_chip_bootstrap": [
    0.6235203975752887,
    0.8134969583816223
   ]
  },
  "test_all_methods_iou": {
   "sar_otsu_vh_raw": 0.7386470428278166,
   "sar_otsu_vh_lee": 0.5328532513725186,
   "sar_ki_vh_lee": 0.4181967396257568,
   "sar_otsu_vv_lee": 0.5662142499133365,
   "sar_splitbased_otsu_vh_lee": 0.2998463833548051,
   "ml_logistic": 0.5657556996333103,
   "ml_random_forest": 0.5385518229231533,
   "ml_gradient_boosting": 0.5400135522675632
  }
 }
}
```
* Within-scene block split is NOT an independent test (same scene, 8-pixel buffer).
* Within-scene result: best = logistic; differences between methods are small (see IoU values).

## H — Model abstention — PASS

```json
{
 "FLD-001 raw (unfiltered) real VH backscatter is not bimodal \u2192 abstains": true,
 "SPI with 20 years of reference \u2192 abstains": true,
 "GEV with 12 annual maxima \u2192 abstains": true,
 "Probability without calibration record \u2192 not issued": true,
 "Stale (30 h) and out-of-range inputs \u2192 abstention reasons": true,
 "Bayesian fusion without validated POD/POFD \u2192 refused": true,
 "Forecast with valid time before issue time \u2192 rejected": true
}
```

## I — Complete web application workflow — PARTIAL

```json
{
 "source": "docs/phase4/e2e-output-phase4.txt",
 "p4_checks": [
  "PASS  P4 page /earth/earth-ai renders",
  "PASS  P4 page /earth/flood-intelligence renders",
  "PASS  P4 page /earth/extreme-weather renders",
  "PASS  P4 page /earth/heatwave-intelligence renders",
  "PASS  P4 page /earth/wildfire-intelligence renders",
  "PASS  P4 page /earth/cyclone-intelligence renders",
  "PASS  P4 page /earth/drought-intelligence renders",
  "PASS  P4 page /earth/change-detection renders",
  "PASS  P4 page /earth/forecast-workspace renders",
  "PASS  P4 page /earth/historical-events renders",
  "PASS  P4 page /research/model-registry renders",
  "PASS  P4 page /research/model-performance renders",
  "PASS  P4 viewer can open the model registry (read-only)",
  "PASS  P4 engines via bridge (10, with evidence)",
  "PASS  P4 model registry served from the real database (\u2265 21 Phase 4 models)",
  "PASS  P4 real-data evaluation (Sen1Floods11 chip) visible",
  "PASS  P4 case studies listed",
  "PASS  P4 oversized flood area rejected (422)",
  "PASS  P4 viewer cannot run Earth AI analyses (403)",
  "PASS  P4 other organisation cannot submit for org A (403)",
  "PASS  P4 flood detection job accepted through the web bridge (202)",
  "PASS  P4 flood job ends honestly (explicit failure when Sentinel-1 is unreachable; no substitute data)",
  "PASS  P4 save analysis configuration (RLS)",
  "PASS  P4 other organisation cannot see the configuration",
  "PASS  P4 delete configuration",
  "PASS  P4 unknown hazard export \u2192 404",
  "118/118 end-to-end checks passed"
 ]
}
```
* Login → region → submit → monitor → result/failed → save configuration → export were exercised through the web bridge.
* With upstream data blocked the job ends with an explicit failure; the successful-result path is covered by API tests with simulated rasters.

## J — Security (organisation isolation of analyses, hazards, forecasts, exposure, configurations) — PASS

```json
{
 "pytest": "...............                                                          [100%]\n",
 "rls_suite": "database/tests/rls_tests_phase4.sql (29 assertions; run by scripts/test-db.sh)"
}
```
