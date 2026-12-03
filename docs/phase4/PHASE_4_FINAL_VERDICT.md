# Phase 4 — Final Verdict

**Overall.** Phase 4 delivers working Earth AI engines, a leakage-safe training-data and experiment framework, a model registry with safe artefacts, database and API extensions with tested organisation isolation, and twelve functional web pages. FLD-001 was evaluated on real satellite data against independent references: first on one chip, then on the 446-chip Sen1Floods11 event holdout run by GitHub Actions on 3 Dec 2026 ([results](PHASE_4_EVENT_HOLDOUT_RESULTS.md)). The atmospheric experiment remains blocked: the GitHub run failed because NOAA moved its ISD-Lite station files, and the downloader has been fixed but not yet re-run. No engine is graded A for science, because software tests are not scientific validation.

Scale: A — implemented and scientifically validated within the explicitly tested scope; B — implemented but requires further validation or resources; C — partially implemented with significant unresolved limitations; D — not implemented or technically blocked.

| Area | Grade | Evidence |
|---|---|---|
| Flood detection (FLD-001) | **B** | Full pipeline (S1 RTC search, Lee, GMM bimodality, split-based Otsu/KI, change detection, permanent water, polygons, areas, exposure). Sen1Floods11 event holdout (446 chips, 11 events, test = Bolivia + India): logistic regression test IoU 0.57 (95 % CI 0.48–0.63, area +5 %) is the best method that maps every chip; RF/GB 0.54. **The API's default split-based Otsu scored 0.30 and over-mapped water 2.6×** on chips. Not A: the operational default is not the evaluated best, and RTC whole-scene performance is unmeasured |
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
| Scientific validation | **B** (flood) / **D** (atmospheric) | Event-holdout protocol executed on real data with bootstrap intervals, coverage reporting and a disclosed correction of the selection rule; atmospheric post-processing not yet executed (data source moved; fixed, awaiting re-run) |
| Web application integration | **B** | 12 pages, generic workspace (region/asset → datasets/model → parameters → run → monitor → cancel → results → exposure → save/export), registry and performance pages; e2e 118/118 and browser checks; successful real-data runs in the UI not observed here |
| Security | **A** (tested scope) | RLS 29/29, API isolation 15/15, triggers, safe artefacts, input bounds; hosted Supabase not exercised |
| Deployment feasibility | **B** | Upgrade verified from two earlier schemas; resource fit measured (≈ 400 MB peak jobs; 1 GB instance recommended); Open-Meteo commercial licensing must be resolved |

## What would raise the grades

1. Re-run the GitHub Actions workflow so the ATM-001 experiment executes with the NOAA NODD source (→ B or better at the lead times where skill is shown).
1a. Evaluate the split-based default and the logistic model on whole Sentinel-1 RTC scenes (e.g. Sen1Floods11 events re-fetched from Planetary Computer); switch the API default only if the result supports it (FLD-001 → A within that scope).
2. Compare FLD-001 with Copernicus EMS products for Kerala 2018 and Assam 2022.
3. Build a calibration record (e.g. heavy-rain exceedance vs station observations) before issuing any probability.
