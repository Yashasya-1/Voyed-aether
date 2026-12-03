# Phase 4 — Model Comparison Results

All numbers below are from real data, copied from `experiments/runs/20261203T021409Z_fld001_sample/metrics.json` and (event holdout) `experiments/runs/20261203T033734Z_fld001_full/reanalysis.json`. Negative and inconclusive results are reported as found.

## FLD-001, whole chip (Sen1Floods11 Spain_7370579; independent hand label)

| Rank | Method | IoU |
|---|---|---|
| 1 | Optical AWEInsh (TOA) | 0.717 |
| 2 | Optical AWEIsh (TOA) | 0.712 |
| 3 | Optical NDWI (TOA) | 0.679 |
| 4 | Optical MNDWI (TOA) | 0.615 |
| 5 | SAR Otsu, Lee VH | 0.594 |
| 6 | SAR Otsu, Lee VV | 0.590 |
| 7 | SAR split-based Otsu, Lee VH (default) | 0.583 |
| 8 | SAR Kittler–Illingworth, Lee VH | 0.532 |
| — | SAR Otsu, unfiltered VH | abstained (not bimodal) |

Why optical wins here: the reference was drawn from Sentinel-2 one day after the Sentinel-1 overpass, under almost cloud-free conditions (1.3 % flagged). This favours optical indices and penalises SAR for any change between the two days. SAR remains the only option under cloud — the usual case during floods — so the result is not a reason to prefer optical operationally, but it is a reason not to over-state SAR accuracy. The default split-based method was slightly worse than global Otsu on this chip; one chip cannot decide between them.

## FLD-001, within-scene blocks (NOT independent)

| Method | IoU on test blocks |
|---|---|
| Logistic regression | 0.633 |
| Random forest | 0.624 |
| Otsu, Lee VH | 0.613 |
| Gradient boosting | 0.606 |
| Split-based Otsu, Lee VH | 0.596 |

The simplest learned model (logistic regression) did best and the more complex gradient boosting did worst; all differences are ≤ 0.04 IoU and come from one scene. No conclusion about ML superiority is drawn.

## FLD-001, Sen1Floods11 event holdout (independent events; 446 chips)

Full tables: [PHASE_4_EVENT_HOLDOUT_RESULTS.md](PHASE_4_EVENT_HOLDOUT_RESULTS.md). Test events Bolivia + India, methods that map every chip:

| Method | Test IoU [95 % CI] | Mapped area vs reference |
|---|---|---|
| Logistic regression (selected on validation) | 0.566 [0.48–0.63] | +5 % |
| Gradient boosting | 0.540 [0.46–0.61] | +22 % |
| Random forest | 0.539 [0.46–0.61] | +23 % |
| Split-based Otsu, Lee VH (API default) | 0.300 [0.22–0.39] | +163 % |

Global thresholds abstained on 60–83 % of test chips; on the chips they did map, logistic regression was 0.04–0.26 IoU better. The within-scene result above (logistic best, small margins) held up on independent events; the sample-chip result (split-based close to global Otsu) did not.

## Pending

* ATM-001 post-processing vs raw NWP and persistence by lead day, plus unseen-station test — the GitHub run failed because NOAA ISD-Lite moved to AWS; fixed, awaiting re-run.
