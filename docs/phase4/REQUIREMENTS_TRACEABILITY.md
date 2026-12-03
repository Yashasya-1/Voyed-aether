# Phase 4 — Requirements Traceability Matrix

Status: Done · Done/⏳ (implemented and tested; real-data validation pending) · Partial · Deferred.

| § | Requirement | Implementation | Verification | Status |
|---|---|---|---|---|
| 2 | Audit, checkpoint | `PHASE_4_INITIAL_AUDIT.md`; tag v0.3.0 | — | Done |
| 3 | Literature review per method | `PHASE_4_SCIENTIFIC_LITERATURE_REVIEW.md` | — | Done |
| 4 | Training data architecture, versioning, leakage prevention | `earth_ai/datasets.py`, `research_datasets.py`, `dataset_versions` | leakage tests; dataset cards | Done |
| 5 | FLD-001 optical, SAR, ML, outputs, independent validation | `earth_ai/flood.py`, job `flood_detection`, experiment | real chip (IoU 0.583); offline full pipeline test | Done/⏳ |
| 6 | FLD-002 susceptibility, categories kept apart, no fake forecasts | `earth_ai/hydrology.py`, jobs `flood_susceptibility`, `river_discharge` | synthetic valley tests | Partial (no hydrological simulation) |
| 7 | ATM-001 indicators, post-processing, lead-time evaluation | `earth_ai/atmosphere.py`, job, experiment | offline pipeline test | Done/⏳ (real data blocked) |
| 8 | FIR-001 clustering, proximity, tracking, FWI | `earth_ai/wildfire.py` | FWI standard record; clustering tests | Done/⏳ |
| 9 | HTW-001 regional definitions, percentiles, duration, exposure | `earth_ai/heatwave.py` | IMD table, reference formulas | Done/⏳ |
| 10 | CYC-001 tracks, playback, official ingestion, proximity | `earth_ai/cyclone.py` | parse/interpolation/proximity tests | Partial (official feed) |
| 11 | DRT-001 SPI, SPEI, VCI/TCI/VHI | `earth_ai/drought.py` | standardisation tests; FAO-56 example | Partial (VCI/TCI data) |
| 12 | CHG-001 methods + confounders | `earth_ai/change.py`, job | synthetic tests | Partial (experimental) |
| 13 | FUS-001 fusion without false precision | `earth_ai/fusion.py`, job | tests; Demo E real S1+S2 | Done/⏳ |
| 14 | PRD-001 records, abstention, no arbitrary confidence | `earth_ai/forecasting.py`, `forecast_records`, `forecast_uncertainty` | tests; DB constraints | Done |
| 15 | Exposure integration for full geometries | `earth_ai/hazard_exposure.py`, `infrastructure_exposure_predictions`, `hazards_for_asset` | Demo C; API tests | Done |
| 16 | Model registry, statuses, safe artefacts, versions on predictions | `model_registry.py`, `catalogue.py`, DB, model cards | tests; RLS R08/R09/R12–R15 | Done |
| 17 | Experiment framework | `experiments.py`, scripts, `experiments/runs` | runs on disk | Done |
| 18 | Validation metrics | `metrics.py` | analytic tests | Done (metrics) / ⏳ (real data) |
| 19 | Historical case studies | `/case-studies`, `PHASE_4_HISTORICAL_CASE_STUDIES.md` | Spain 2019 executed | Partial |
| 20 | Web pages (12) with map, region, dataset, time, controls, status, results, sources, model, uncertainty, limitations, exposure | `components/earth-ai/*`, pages | build, e2e, browser | Done |
| 21 | Hazard map layers with legend, units, time, source, resolution, opacity | result map + raster preview + legend + opacity | browser screenshots | Partial (raster not draped on globe; before/after imagery only via files) |
| 22 | Forecast workspace (13 steps) | `/earth/forecast-workspace` | e2e | Done (baseline comparison shown via Model Performance) |
| 23 | Backend modules, async jobs, cancellation, timeouts, memory bounds | `earth_ai_service.py`, `jobs.py` | API tests (cancel) | Done |
| 24 | Database extensions with RLS, audit, retention | 0007, 0130, seed 0004 | RLS 29/29; upgrade verification | Done |
| 25 | API endpoints + OpenAPI | `routers/earth_ai.py` | API tests; openapi.json | Done |
| 26 | Deterministic explanations | `earth_ai/explain.py` | tests | Done |
| 27 | CPU/budget constraints, measurements | bounded engines | `PHASE_4_RESOURCE_CONSUMPTION.md` | Done |
| 28 | Priorities 1–5 | FLD-001, ATM-001, FUS-001, exposure, registry | — | Done (ATM real validation blocked) |
| 29 | Demonstrations A–J | `run_phase4_demonstrations.py` | report 20261203T021408Z | Partial (B, D blocked) |
| 30 | Acceptance tests | `PHASE_4_TEST_RESULTS.md` | — | Reported |
| 31 | 31 documents + cards + plots + diagrams + README/CHANGELOG/traceability | `docs/phase4/`, `docs/architecture.md` | — | Done (forecast-error and calibration plots await real runs) |
| 32 | Verdicts | `PHASE_4_FINAL_VERDICT.md` | — | Done |
| 33 | Mandatory rules (no fabrication, no leakage, negative results, no unsupported claims, no credentials, no auth bypass) | throughout | tests, docs | Done |
