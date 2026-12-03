# Phase 4 — Scientific Validation

Validation was planned per the brief (§18). Real-data evaluation was possible only for what was reachable from the build environment; everything else is implemented, tested with synthetic or analytic references, and automated for GitHub Actions. Synthetic tests are not counted as scientific validation.

| Requirement | Metrics implemented | Real-data result | Status |
|---|---|---|---|
| Flood detection | precision, recall, F1, IoU, FAR, area error, coverage | Sen1Floods11 event holdout, 446 chips: best full-coverage method (logistic) test IoU 0.566 [0.48–0.63]; API default 0.300 [0.22–0.39] | **evaluated** (Sen1Floods11 scope; [results](PHASE_4_EVENT_HOLDOUT_RESULTS.md)) |
| Atmospheric forecasting | MAE, RMSE, bias, skill vs raw and persistence, by lead | none (GitHub run: ISD-Lite moved to NOAA NODD; downloader fixed) | **blocked — re-run pending** |
| Hazard classification | precision, recall, PR-AUC, POD, FAR, CSI | FLD-001 chip (as above) | partial |
| Probabilistic forecasting | Brier, BSS, CRPS, reliability, ECE, interval coverage | none (no probabilistic product issued) | not executed |
| Generalisation (regions, seasons, intensities, resolutions) | per-event / per-station / per-lead breakdowns implemented | FLD-001 per event: logistic IoU 0.48 (Paraguay) – 0.71 (Bolivia) | partial (flood, 11 events) |

## Analytic / reference checks that passed

CRPS (ensemble = brute force; Gaussian = numerical integral); GEV parameter recovery; geodesic pixel area vs ellipsoidal area (0.2 %); Otsu/KI on bimodal backscatter; HAND on a synthetic valley; FWI first standard test record (±0.01); heat index (NWS table); Stull wet-bulb worked example; FAO-56 extraterrestrial radiation example; SPI/SPEI standardisation.

## Scientific findings from the real data

1. Unfiltered Sentinel-1 VH on the Spain chip is not bimodal (GMM Ashman D = 1.32); after Lee filtering it is (D = 2.94). The engine therefore abstains without speckle filtering instead of applying an arbitrary threshold.
2. SAR thresholding under-detects water on this chip (recall 0.67).
3. Optical indices outperform SAR against a Sentinel-2-derived label (expected bias of the reference).
4. Sentinel-1 and Sentinel-2 water maps 28 h apart disagree on 24.6 % of jointly observed 49 m cells.
5. Event holdout: logistic regression is the best full-coverage method (test IoU 0.57); tree ensembles add nothing; the split-based default over-maps water 2.6× on chips; global thresholds abstain on most chips and are worse even where they map. The original "highest validation IoU" selection rule ignored coverage and picked an 83 %-abstaining method; it was corrected (≥ 90 % coverage) and the correction is disclosed.

## Not claimed

No engine is "validated within scope" (no acceptance criteria were pre-stated and met). No forecast skill is claimed at any lead time. No probability is issued. No flood-mapping accuracy is claimed outside Sen1Floods11 chips (GRD, 11 events).

## How validation completes

Run **Actions → Scientific demonstrations (live data)**. It executes the Sen1Floods11 event-holdout experiment (446 chips) and the ATM-001 experiment, writes runs to `experiments/runs/`, and uploads them. Commit those runs and run `python scripts/build_phase4_catalogue.py` — real metrics flow into the registry and the database seed automatically; the full FLD-001 run marks its selected model `scientifically_evaluated` with its stated scope.
