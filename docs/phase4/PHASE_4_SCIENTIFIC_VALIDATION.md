# Phase 4 — Scientific Validation

Validation was planned per the brief (§18). Real-data evaluation was possible only for what was reachable from the build environment; everything else is implemented, tested with synthetic or analytic references, and automated for GitHub Actions. Synthetic tests are not counted as scientific validation.

| Requirement | Metrics implemented | Real-data result | Status |
|---|---|---|---|
| Flood detection | precision, recall, F1, IoU, FAR, area error | 1 independent chip: IoU 0.583 (default), 0.532–0.717 across methods | **partially evaluated** (n = 1 chip) |
| Atmospheric forecasting | MAE, RMSE, bias, skill vs raw and persistence, by lead | none | **blocked** |
| Hazard classification | precision, recall, PR-AUC, POD, FAR, CSI | FLD-001 chip (as above) | partial |
| Probabilistic forecasting | Brier, BSS, CRPS, reliability, ECE, interval coverage | none (no probabilistic product issued) | not executed |
| Generalisation (regions, seasons, intensities, resolutions) | per-event / per-station / per-lead breakdowns implemented | none | **blocked** |

## Analytic / reference checks that passed

CRPS (ensemble = brute force; Gaussian = numerical integral); GEV parameter recovery; geodesic pixel area vs ellipsoidal area (0.2 %); Otsu/KI on bimodal backscatter; HAND on a synthetic valley; FWI first standard test record (±0.01); heat index (NWS table); Stull wet-bulb worked example; FAO-56 extraterrestrial radiation example; SPI/SPEI standardisation.

## Scientific findings from the real data

1. Unfiltered Sentinel-1 VH on the Spain chip is not bimodal (GMM Ashman D = 1.32); after Lee filtering it is (D = 2.94). The engine therefore abstains without speckle filtering instead of applying an arbitrary threshold.
2. SAR thresholding under-detects water on this chip (recall 0.67).
3. Optical indices outperform SAR against a Sentinel-2-derived label (expected bias of the reference).
4. Sentinel-1 and Sentinel-2 water maps 28 h apart disagree on 24.6 % of jointly observed 49 m cells.

## Not claimed

No engine is "validated within scope". No forecast skill is claimed at any lead time. No probability is issued. No accuracy is claimed outside the single evaluated chip.

## How validation completes

Run **Actions → Scientific demonstrations (live data)**. It executes the Sen1Floods11 event-holdout experiment (446 chips) and the ATM-001 experiment, writes runs to `experiments/runs/`, and uploads them. Commit those runs and run `python scripts/build_phase4_catalogue.py` — real metrics flow into the registry and the database seed automatically; the full FLD-001 run marks its selected model `scientifically_evaluated` with its stated scope.
