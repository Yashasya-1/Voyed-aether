# Phase 4 — Demonstration Results

Runner: `scripts/run_phase4_demonstrations.py`. Latest build-environment run: `docs/phase4/demonstrations/20261203T021408Z/report.md` (+ `results.json`). Network access here: package registries and GitHub raw content only.

| Demo | Scenario | Status | Evidence |
|---|---|---|---|
| A | Satellite flood detection vs independent reference | **PARTIAL** | Real Sentinel-1 + independent hand label (Sen1Floods11 Spain_7370579): default split-based Otsu IoU 0.583 (P 0.823, R 0.666, FAR 0.177, area −19 %); all methods 0.532–0.717. Full 446-chip event holdout BLOCKED (GCS 403) |
| B | Forecast post-processing vs observations | **BLOCKED** | Open-Meteo Previous Runs and NOAA NCEI unreachable for all 8 stations (recorded in `experiments/runs/*_atm001_postprocessing`) |
| C | Infrastructure flood exposure | **PASS** | Real FLD-001 water (117 polygons) × demonstration geometries: road intersects 25.6 % of its length (1,190 m); facility 501 m from water. Figure `figures/fld001_exposure_map.png` |
| D | Forecast infrastructure exposure | **BLOCKED** | Open-Meteo unreachable. API path verified with simulated forecast (arrival time, forecast records, exposure) |
| E | Multimodal fusion | **PARTIAL** | Real S1 water + S2 MNDWI water, 28 h apart, aligned to 0.0005° (≈ 49 m) by fraction; disagreement 24.6 %; AND-fused IoU 0.597. NWP/DEM layers blocked |
| F | Historical event reconstruction | **PARTIAL** | Spain DANA floods (17 Sept 2019 S1 vs 18 Sept S2 label): IoU 0.583. Kerala/Assam/Pakistan/Amphan/Biparjoy ready but blocked |
| G | Model comparison | **PARTIAL** | Whole chip: optical AWEInsh 0.717 best, SAR 0.53–0.59. Within-scene blocks (not independent): logistic 0.633 > RF 0.624 > Otsu 0.613 > HGB 0.606 > split-based 0.596. Event-holdout comparison BLOCKED |
| H | Model abstention | **PASS** | 7/7: unfiltered real VH not bimodal → abstain; SPI with 20 y → abstain; GEV with 12 maxima → abstain; no calibration → no probability; stale + out-of-range inputs → 2 reasons; Bayesian fusion without POD/POFD → refused; valid < issue → rejected |
| I | Web application workflow | **PARTIAL** | e2e: login → flood page → submit (202) → monitor → explicit failure (Sentinel-1 unreachable, no substitute data) → save/delete configuration → export 404 for unknown; browser screenshots `screenshots/p4-*.png`. Successful-result path covered by API tests with simulated rasters |
| J | Security | **PASS** | Phase 4 API isolation tests 15/15; RLS 29/29 |

To complete A, B, D, E, F and G with real data: GitHub → Actions → **Scientific demonstrations (live data)** → Run workflow (≈ 1–3 h); download the `scientific-demonstrations` artifact (it includes `experiments/runs/`).
