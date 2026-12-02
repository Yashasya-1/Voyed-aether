# Phase 2 — Test Results (2026-12-02, build workspace)

All commands were run from a clean state in the workspace (Python 3.13, Node 22, PostgreSQL 16 + PostGIS 3).

| Suite | Command | Result |
|---|---|---|
| Python lint | `ruff check .` | **pass** (0 findings) |
| Engines + worker | `pytest engines/tests services/scientific-engine/tests` | **110 passed** |
| — of which demonstration code paths | `engines/tests/test_demonstration_paths.py` | 3 passed (C, D, E against fixtures; D asserts G5 from real transcribed Kp) |
| API | `cd services/api && pytest` | **67 passed** (33 Phase 1 + 34 Phase 2, incl. start-up recovery of interrupted jobs) |
| Database RLS — Phase 1 | `scripts/test-db.sh` | **28/28** |
| Database RLS — Phase 2 | same | **15/15**; idempotent re-apply OK |
| Supabase upgrade path | Phase 1 DB → `supabase_phase2_upgrade.sql` ×2 → both suites | **28/28, 15/15** |
| Web lint / typecheck | `npm run lint`, `npm run typecheck` | **pass** |
| Web unit | `vitest run` | **31 passed** |
| Web production build | `npm run build` | **pass** (Next.js 16.4.6; all 26 page/route handlers compiled) |
| End-to-end (real API + Next.js + fake Supabase auth/PostgREST) | `scripts/e2e-local.sh` | **59/59** — `docs/phase2/e2e-output-phase2.txt` |
| Browser UI (puppeteer) | `tests/e2e/ui_phase2.mjs` | 7 screenshots, 0 page errors, 0 horizontal overflow at 390 px, globe canvas rendered |
| Secret scan | grep for keys and JWTs, excluding fixtures/tests | **no findings** |
| Connectivity diagnostic | `scripts/check_connectivity.py` | **0 OK / 19 FAILED / 1 SKIPPED** (all blocked by the workspace proxy) — `connectivity_report_buildenv.json` |
| Real-data demonstrations | `scripts/run_demonstrations.py` | **A–F BLOCKED** (network) |

## Failures and caveats (reported, not hidden)

- **Connectivity and demonstrations fail in this environment** because outbound access to all scientific providers is denied. This is an environment limit, not a code defect, but it means live behaviour is **unverified**.
- The browser console during e2e shows `503` for scientific panels. This is the intended honest response when upstream is unreachable. Panels show "Source unavailable" and no data.
- An earlier draft of demo E reported PASS while every fetch had failed, because only the offline Vallado check ran. This was fixed: E now raises BLOCKED when no element set is retrieved, and a code-path test covers the fix.
- Running the Phase 1 RLS suite with the dev seed (`0900`) applied makes T25 fail, because the test counts organisations. The CI and `test-db.sh` path does not apply that seed.
- The Starlette `TestClient` deprecation warning (httpx) is not yet addressed.
