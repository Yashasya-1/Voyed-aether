# Phase 3 — Test Results (2026-12-02, build workspace)

Every test is reported as passed, failed, blocked or not executed.

| Suite | Command | Result |
|---|---|---|
| Python lint | `ruff check .` | **passed** |
| Engines + worker | `pytest engines/tests services/scientific-engine/tests` | **159 passed** (110 Phase 1/2 + 49 Phase 3) |
| API | `cd services/api && pytest` | **93 passed** (67 Phase 1/2 + 26 Phase 3 against real PostgreSQL + RLS via the shim) |
| RLS Phase 1 / 2 / 3 | `scripts/test-db.sh` | **28/28 · 15/15 · 29/29 passed**; idempotent re-apply passed |
| Supabase upgrade path (Phase 1 schema from git `15ecf68` → `supabase_upgrade_to_phase3.sql` ×2) | manual script | **passed**; then 28/28, 15/15, 29/29 |
| Web lint / typecheck | eslint (0 warnings), tsc | **passed** |
| Web unit tests | vitest | **40 passed** |
| Web production build | `next build` | **passed** (all routes incl. 9 infrastructure routes) |
| End-to-end (Next.js → API → fake GoTrue + real PostgreSQL for Phase 3 tables) | `scripts/e2e-local.sh` | **92/92 passed** (33 Phase 3 checks) — `docs/phase3/e2e-output-phase3.txt` |
| Browser (puppeteer, Chrome, SwiftShader WebGL) | `ui_phase3.mjs` | **passed**: 12 screenshots; globe canvas present; point placed by clicking the globe in the wizard; exposure page shows an explicit failure; mobile overflow 0; no page errors |
| Secret scan (keys, JWTs, service and cron secrets) | grep scan | **passed** (no matches) |
| Phase 3 demonstrations | `run_phase3_demonstrations.py` | E **passed**, G **passed**, H **partial**, A–D and F **blocked** (network) |
| Phase 2 demonstrations | `run_demonstrations.py` | **blocked** (unchanged; network) |
| Connectivity diagnostic | `check_connectivity.py` | **blocked**: 0 of 19 reachable in the workspace |

## Acceptance tests (brief §25)

| Acceptance criterion | Status | Evidence |
|---|---|---|
| Existing authentication remains functional | passed | e2e login/logout/remember-me checks |
| Existing scientific integrations remain functional | passed (software) / blocked (live) | Phase 2 tests pass; live data blocked here |
| Existing Earth and Space pages operational | passed | e2e navigation checks |
| Users can register terrestrial assets | passed | API + e2e |
| Users can register spacecraft | passed (simulated catalogue + manual TLE) / blocked (live CelesTrak) | API tests |
| Users can upload geographic boundaries | passed | import tests (CSV, GeoJSON, KML, KMZ, GPKG); e2e multipart |
| Assets appear correctly on the globe | passed | screenshots p3-01, p3-03; bbox RPC tests |
| Environmental observations associated with assets | passed (simulated) / blocked (live) | API exposure tests; Demos A–C blocked |
| Historical exposure can be retrieved | passed (software) / blocked (live POWER) | engine historical tests |
| Forecast exposure where available | passed (simulated) / blocked (live) | API tests |
| Thresholds can be configured | passed | API, RLS Q09, UI screenshot p3-05 |
| Exceedances correctly identified | passed | 7 THR-001 tests + API |
| Monitoring executions recorded | passed | API + e2e (failure path recorded) |
| Alerts appear in the frontend | passed | e2e + screenshot p3-06/p3-11 (labelled test fixture); real-data path Demo F blocked |
| Asset comparisons work | passed | API test |
| Provenance preserved | passed | parameter provenance tests; stored record contents |
| Missing engineering information handled | passed | Demo H (partial), API insufficient-information test |
| Unsupported scientific judgements not generated | passed | vulnerability exposure-only tests; no probability in outputs |
| Organisation isolation enforced | passed | RLS 29/29, API, e2e, Demo G |
| API authorisation enforced | passed | 401/403/404 tests |
| Database migrations execute correctly | passed | fresh + upgrade path + idempotency |
| Existing automated tests still pass | passed | all suites above |
| Production build completes | passed | `next build` |

## Failures found and fixed during Phase 3

1. **Geocode route missing from the bridge.** The globe's place search (Phase 2) called `v1/geocode`, which the web bridge's allow-list did not include, so it always returned 404 through the UI. Fixed and covered by the wizard search.
2. **Orbital window bound.** A 7-day window at a 60 s step exceeded the engine limit and raised a 500-class error. The API now rejects it up front with a 422 explaining the 2,000-sample limit.
3. **CelesTrak empty result.** CelesTrak's documented "No GP data found" text reply was treated as a provider failure (503). It now returns 404 `not_in_catalogue`.
4. **Cesium widget CSS** was not loaded in the new map components, so controls rendered unstyled. Fixed.
5. **Storage growth.** Monitoring records were 60+ KB. They are now compacted to about 14.5 KB, and exposure retention defaults to 60 days.

## Known warnings

- The Starlette `TestClient`/httpx deprecation warning is still present (carried over from Phase 2).
- Phase 1 browser-check console 503s: these are honest upstream failures in the blocked workspace.
