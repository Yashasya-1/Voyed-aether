# Phase 4 — Test Results (2026-12-03, build workspace)

| Suite | Command | Result |
|---|---|---|
| Python lint | `ruff check .` | **passed** |
| Engines + worker | `pytest engines/tests services/scientific-engine/tests` | **211 passed** (159 earlier + 49 Phase 4 engine incl. ISD-Lite mirror test + 3 offline experiment-pipeline tests incl. coverage-aware selection) |
| API | `cd services/api && pytest` | **108 passed** (93 earlier + 15 Phase 4 against real PostgreSQL/RLS via the shim) |
| RLS Phase 1 / 2 / 3 / 4 | `scripts/test-db.sh` | **28/28 · 15/15 · 29/29 · 29/29**; idempotent re-apply passed |
| Supabase upgrade path | `scripts/verify-upgrade.sh v0.3.0` and `… 15ecf68` | **passed** (upgrade applied twice, all suites pass) |
| Web lint / typecheck | eslint (0 warnings), tsc | **passed** |
| Web unit tests | vitest | **46 passed** (6 new for the Earth AI request builder) |
| Web production build | `next build` | **passed** (12 new routes) |
| End-to-end | `scripts/e2e-local.sh` | **118/118 passed** (26 Phase 4 checks) — `docs/phase4/e2e-output-phase4.txt` |
| Browser (puppeteer + Chrome) | `ui_phase4.mjs` | **passed**: no page errors; mobile overflow 0; real evaluation shown in the registry; job outcome shown (FAILED with the upstream reason) |
| Phase 4 demonstrations | `run_phase4_demonstrations.py` | Build env: C, H, J PASS; A, E, F, G, I PARTIAL; B, D BLOCKED. **GitHub Actions (live): A, C, D, G, H, J PASS; E, F, I PARTIAL; B BLOCKED** |
| Real-data experiment | `fld001_sen1floods11.py --mode sample` | **executed** on real data |
| Real-data experiments | `fld001 --mode full`, `atm001_postprocessing` | FLD-001 full **executed** in GitHub Actions (446 chips, 14 min, 451 MB peak); ATM-001 **failed** (ISD-Lite moved; fixed) |
| Secret scan | grep for keys/JWTs | **passed** |

## Acceptance tests (§30)

| Criterion | Status | Evidence |
|---|---|---|
| Phase 1–3 functionality operational | passed | all earlier suites + e2e |
| Authentication secure | passed | e2e auth checks; 401 tests |
| Organisation isolation intact | passed | RLS 29/29; API; Demo J |
| Datasets versioned | passed | SHA-256 manifest versions; `dataset_versions` seeded |
| Provenance preserved | passed | dataset cards; result provenance blocks |
| Training/test separation | passed | leakage tests; event holdout executed on real data (whole events held out) |
| ≥ 1 flood pipeline processes real satellite data | **passed** | Sen1Floods11 Sentinel-1 chip |
| Flood detection evaluated vs independent reference | **passed (n = 1 chip)** | Demo A |
| ≥ 1 atmospheric baseline evaluated | **blocked** | Demo B (real); synthetic pipeline test passed |
| ML compared with baselines | **passed** | Demo G; event holdout: logistic 0.566 vs split-based 0.300 (test) |
| Model versions recorded | passed | registry, DB, every stored result |
| Hazard maps geographically aligned | passed | geodesic area test; polygons from raster transform; fusion audit |
| Exposure calculations work | passed | Demo C; API tests |
| Issue/valid times represented | passed | DB generated lead time; constraints; API test |
| Uncertainty communicated accurately | passed | uncertainty field on every result; no probabilities issued |
| Missing data → abstention | passed | Demo H |
| Jobs execute through the web app | passed | e2e P4 (submit, monitor, honest failure) |
| Results saved and retrieved | passed | API tests (hazard event, export, asset hazards); configurations |
| Computational limits enforced | passed | 422 tests; pixel caps |
| Migrations execute correctly | passed | test-db, verify-upgrade |
| Existing automated tests pass | passed | above |
| Production build | passed | `next build` |

## Defects found and fixed during Phase 4

1. Ashman's D computed from a threshold split always exceeded 2 even for unimodal data (a split Gaussian gives D ≈ 2.65) → replaced by a two-component Gaussian-mixture fit; unimodal test now abstains.
2. ISI multiplied by 0.208 twice (constant 19.115 already includes it) → fixed; standard test record reproduced.
3. Forecast exposure always "insufficient information" because of a unit-label mismatch (°C vs degC) → canonical units shared with Phase 3.
4. Re-applying migration 0006 after 0007 failed (retention CHECK) → `NOT VALID`.
5. Upgrade verification hid failures because notices were suppressed → script fixed.
