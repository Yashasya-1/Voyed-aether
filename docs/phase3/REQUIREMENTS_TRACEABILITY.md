# Phase 3 — Requirements Traceability Matrix

Status meanings:

- **Done**: implemented and tested.
- **Done/⏳**: implemented and tested offline or with simulated upstreams; live validation pending.
- **Partial**: partly implemented; see the limitations document.
- **Deferred**: assigned to a later phase.

| # | Brief requirement | Implementation | Verification | Status |
|---|---|---|---|---|
| 1 | Initial audit | `PHASE_3_INITIAL_AUDIT.md` | — | Done |
| 2 | Classification groups A–E | `infrastructure/classification.py`, seed 0003 (generated) | engine tests, seed-consistency test | Done |
| 3.1 | Manual registration | `register_asset()`, `POST /assets`, wizard | API, RLS Q01–Q06, e2e | Done |
| 3.2 | Globe placement / drawing | `geometry-picker.tsx` | browser script (click-to-place) | Done |
| 3.3 | Location search | geocode bridge rule + picker | e2e | Done/⏳ |
| 3.4 | Upload CSV/GeoJSON/KML/KMZ/GPKG | `geo_io.py`, `POST /assets/import` | engine import tests, injection test, e2e multipart | Done |
| 3.5 | Groups, priorities, archive, search/filter, history, export | `asset_groups*`, `asset_audit_log`, list endpoints, `export` | API + RLS | Done |
| 4 | Terrestrial profiles with provenance, no invention | `asset_parameters`, `validate_parameter` | tests: manufacturer_spec needs a reference; unknowns | Done |
| 5 | Orbital profiles, element sets | `orbital_element_sets`, `satellite_profiles` extension, catalogue/manual TLE | API (simulated CelesTrak), checksum tests | Done/⏳ |
| 6 | Digital representation (not a validated twin) | asset page tabs, labelling | screenshots | Done |
| 7 | AETHER-GEO-001 | `geo001.py` | reference tests (Vincenty, areas, raster, slope) | Done (sources partial) |
| 8 | AETHER-EXP-E01 | `exposure/terrestrial.py`, `infra_service.terrestrial_exposure` | engine + API tests; Demos A–C blocked | Done/⏳ |
| 9 | AETHER-EXP-S01 | `exposure/orbital.py`, `orbital_exposure` | engine + API tests; Demo D blocked | Done/⏳ |
| 10 | Drag foundation | `orbital_mechanics/drag.py` | analytic tests; Demo E PASS | Done |
| 11 | THR-001 | `thresholds/thr001.py`, `operational_thresholds` | 7+ engine tests, API | Done |
| 12 | Vulnerability framework | `vulnerability.py`, `vulnerability_parameters` | exposure-only and fragility-gate tests | Done |
| 13 | Monitoring, dedup, cooldown, no 24/7 claim | `run_monitoring`, `run_due`, dedup index | API + e2e; Demo F blocked | Done/⏳ |
| 14 | UI pages (9 routes + map) | `app/(app)/infrastructure/*` | build, e2e, screenshots p3-01…12 | Done |
| 15 | Compare | `POST /compare`, `CompareView` | API | Done |
| 16 | Database tables + RLS | migration 0006, policies 0120 | RLS 29/29, upgrade path | Done |
| 17 | API endpoints | `routers/infrastructure.py` (32 ops), OpenAPI | API tests | Done |
| 18 | Explanation layer (deterministic) | `explanation.py` | engine tests | Done |
| 19 | Demonstrations A–H | `run_phase3_demonstrations.py`, `demonstrations.yml` | E, G PASS; H PARTIAL; A–D, F BLOCKED | Partial |
| 20 | Scientific validation | `PHASE_3_SCIENTIFIC_VALIDATION.md` | analytic done; live pending | Partial |
| 21 | Acceptance tests | `PHASE_3_TEST_RESULTS.md` | — | Done (blocked items stated) |
| 22 | 24 documents | `docs/phase3/` | — | Done |
| 23 | README, CHANGELOG, traceability, diagrams, ERD, deployment | README, CHANGELOG, this file, `architecture.md`, `PHASE_3_DATABASE_MIGRATIONS.md`, `PHASE_3_DEPLOYMENT_GUIDE.md` | — | Done |
| 24 | Verdicts A–D | `PHASE_3_FINAL_VERDICT.md` | — | Done |
| — | Land cover / water / coastline sources | — | — | Deferred (Phase 4) |
| — | Spacecraft threshold monitoring, radiation belts | — | — | Deferred (Phase 5) |

## Mandatory rules

| Rule | How it is enforced |
|---|---|
| No fabricated specifications or observations | Provenance enum; `manufacturer_spec`/`standard` require a reference; unknowns stored as unknown; upstream failures are reported as errors |
| No invented probabilities or risk scores | Vulnerability is exposure-only; fragility needs a validated, cited curve |
| No safety certification or operational clearance | Disclaimers in explanations, the UI and the README; runway components are labelled illustrative |
| No silent synthetic substitution | Simulated data appear only in tests and labelled fixtures; e2e checks for explicit failure |
| No credentials or private information exposed | Secret scan; service key server-only; 404 for other organisations' assets |
| No auth bypass | Every route requires the user's JWT; the cron route needs the secret |
| No unverified monitoring claim | UI text says on demand; ADR-017 |
| Offline fixtures preserved | Phase 1/2 fixtures untouched; tests pass |
