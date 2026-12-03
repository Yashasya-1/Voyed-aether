# Phase 4 — Final Verdict

**Overall.** Phase 4 delivers working Earth AI engines, a leakage-safe training-data and experiment framework, a model registry with safe artefacts, database and API extensions with tested organisation isolation, and twelve functional web pages. One flood-detection pipeline was evaluated on real satellite data against an independent reference (one chip). Most real-data validation remains blocked by the build environment's network and is automated in GitHub Actions. No engine is graded A for science, because software tests are not scientific validation.

Scale: A — implemented and scientifically validated within the explicitly tested scope; B — implemented but requires further validation or resources; C — partially implemented with significant unresolved limitations; D — not implemented or technically blocked.

| Area | Grade | Evidence |
|---|---|---|
| Flood detection (FLD-001) | **B** | Full pipeline (S1 RTC search, Lee, GMM bimodality, split-based Otsu/KI, change detection, permanent water, polygons, areas, exposure); real evaluation on 1 independent chip (IoU 0.583 default; 0.53–0.72 across methods); abstains correctly on non-bimodal real data; event-holdout over 11 events implemented and tested offline but blocked |
| Flood susceptibility (FLD-002 static) | **B** | HAND/TWI screening implemented and tested on synthetic terrain; not compared with observed floods |
| Flood forecasting | **C** | GloFAS discharge context vs its own climatology only; no hydrological simulation, no calibrated flood forecast |
| Atmospheric forecasting (ATM-001) | **C** | Indicators implemented; post-processing pipeline implemented and tested offline; real-data experiment blocked; MOS not applied |
| Wildfire intelligence | **B** | Clustering, tracking, proximity, FWI (standard test record reproduced; equations checked against CFS source); no real-data evaluation; no susceptibility or spread |
| Heatwave intelligence | **B** | IMD and percentile definitions, heat index/wet-bulb checked against references; not compared with IMD bulletins |
| Cyclone intelligence | **C** | IBTrACS history, playback, proximity; official forecast feed not integrated; no ML post-processing |
| Drought intelligence | **B** (SPI/SPEI) / **D** (VCI/TCI data) | SPI/SPEI with 30-year rule tested; vegetation indices not wired to data |
| Environmental change detection | **C** | Methods implemented, experimental; no labelled real change evaluation |
| Multimodal data fusion | **B** | Resolution-honest alignment, temporal selection, decision and gated Bayesian fusion; partially demonstrated on real S1 + S2 |
| Probabilistic forecasting | **B** | Records, abstention, calibration gate, metrics and GEV implemented and verified analytically; no real calibration, so no probabilities issued |
| Infrastructure exposure integration | **B** | Footprint, forecast, proximity and track exposure stored per asset with isolation triggers; Demo C on real water polygons |
| Scientific model management | **A** (tested scope: registry, statuses, safe artefacts, versions on predictions) | 21 models with evidence-based statuses; pickle refused; SHA-256 checks; DB constraints; tests |
| Scientific validation | **C** | Real-data evaluation n = 1 chip; atmospheric and full flood evaluations blocked |
| Web application integration | **B** | 12 pages, generic workspace (region/asset → datasets/model → parameters → run → monitor → cancel → results → exposure → save/export), registry and performance pages; e2e 118/118 and browser checks; successful real-data runs in the UI not observed here |
| Security | **A** (tested scope) | RLS 29/29, API isolation 15/15, triggers, safe artefacts, input bounds; hosted Supabase not exercised |
| Deployment feasibility | **B** | Upgrade verified from two earlier schemas; resource fit measured (≈ 400 MB peak jobs; 1 GB instance recommended); Open-Meteo commercial licensing must be resolved |

## What would raise the grades

1. Run the GitHub Actions workflow: the Sen1Floods11 event holdout (FLD-001 → A within the Sen1Floods11 scope if results hold up) and the ATM-001 experiment (→ B or better at the lead times where skill is shown).
2. Compare FLD-001 with Copernicus EMS products for Kerala 2018 and Assam 2022.
3. Build a calibration record (e.g. heavy-rain exceedance vs station observations) before issuing any probability.
