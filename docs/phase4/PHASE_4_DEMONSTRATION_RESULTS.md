# Phase 4 — Demonstration Results

Runner: `scripts/run_phase4_demonstrations.py`. Runs: build environment `docs/phase4/demonstrations/20261203T021408Z/` (network restricted) and **GitHub Actions (live data) `docs/phase4/demonstrations/20261203T033726Z/` and `20261203T050710Z/`** (the second reproduced the event holdout exactly with the corrected selection rule) (with a post-run [addendum](demonstrations/20261203T033726Z/REANALYSIS.md)). The table shows the best evidence from either run.

| Demo | Scenario | Status | Evidence |
|---|---|---|---|
| A | Satellite flood detection vs independent reference | **PASS** | Sample chip: split-based Otsu IoU 0.583. GitHub run: 446-chip event holdout executed — logistic test IoU 0.566 [0.48–0.63]; split-based default 0.300 (see [results](PHASE_4_EVENT_HOLDOUT_RESULTS.md)) |
| B | Forecast post-processing vs observations | **BLOCKED** | Run 2: NCEI answered 301 (ISD-Lite moved to NOAA NODD on AWS) — fixed. Run 3 (`20261203T050710Z`): NODD reachable, but the default period ran to Nov 2026 and ISD has no data after 24 Aug 2025 (superseded) — periods now train 2024 / validate Jan–Mar 2025 / test Apr–Aug 2025. Re-run pending |
| C | Infrastructure flood exposure | **PASS** | Real FLD-001 water (117 polygons) × demonstration geometries: road intersects 25.6 % of its length (1,190 m); facility 501 m from water. Figure `figures/fld001_exposure_map.png` |
| D | Forecast infrastructure exposure | **PASS** | GitHub run with a live Open-Meteo forecast: threshold exceeded, arrival 2026-12-06 07:00 UTC, 300 min; deterministic NWP, no calibrated uncertainty (threshold set for demonstration) |
| E | Multimodal fusion | **PARTIAL** | Real S1 water + S2 MNDWI water, 28 h apart, aligned to 0.0005° (≈ 49 m) by fraction; disagreement 24.6 %; AND-fused IoU 0.597. NWP/DEM layers blocked |
| F | Historical event reconstruction | **PARTIAL** | Spain DANA floods (17 Sept 2019 S1 vs 18 Sept S2 label): IoU 0.583. Kerala/Assam/Pakistan/Amphan/Biparjoy ready but blocked |
| G | Model comparison | **PASS** | Event holdout (test): logistic 0.566 > HGB 0.540 ≈ RF 0.539 > split-based 0.300; abstaining thresholds worse than logistic on the chips they map. Within-scene and sample-chip comparisons as before |
| H | Model abstention | **PASS** | 7/7: unfiltered real VH not bimodal → abstain; SPI with 20 y → abstain; GEV with 12 maxima → abstain; no calibration → no probability; stale + out-of-range inputs → 2 reasons; Bayesian fusion without POD/POFD → refused; valid < issue → rejected |
| I | Web application workflow | **PARTIAL** | e2e: login → flood page → submit (202) → monitor → explicit failure (Sentinel-1 unreachable, no substitute data) → save/delete configuration → export 404 for unknown; browser screenshots `screenshots/p4-*.png`. Successful-result path covered by API tests with simulated rasters |
| J | Security | **PASS** | Phase 4 API isolation tests 15/15; RLS 29/29 |

To complete B (and E/F, which need Planetary Computer) with real data: GitHub → Actions → **Scientific demonstrations (live data)** → Run workflow (≈ 1–3 h); download the `scientific-demonstrations` artifact (it includes `experiments/runs/`).
