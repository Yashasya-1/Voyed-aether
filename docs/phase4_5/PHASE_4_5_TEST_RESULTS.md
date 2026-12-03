# Phase 4.5 — Test Results (combined with Phase 4.6, v0.4.6)

Run on 3 Dec 2026 in the build environment (Linux; PostgreSQL 16 + PostGIS; Node 20; Python 3.12; headless Chrome).

| Suite | Command | Result | Baseline (v0.4.1) |
|---|---|---|---|
| Python lint | `ruff check services engines scripts` | pass | pass |
| Engines + experiments (offline) | `pytest engines` | **214 passed** | 211 |
| API (real PostgreSQL + RLS through the PostgREST shim) | `cd services/api && pytest` | **154 passed** | 108 |
| RLS Phase 1 / 2 / 3 / 4 / 4.5 | `scripts/test-db.sh` | **28 · 15 · 29 · 29 · 24** (all pass; idempotent re-apply) | 28 · 15 · 29 · 29 |
| Supabase upgrade | `scripts/verify-upgrade.sh v0.3.0`, `v0.4.0`, `v0.4.5-core` | pass (applied twice, all suites) | v0.3.0 |
| Web lint / types | `eslint src`, `tsc --noEmit` | 0 problems | pass |
| Web unit | `vitest` | **57 passed** | 46 |
| Web build | `next build` | pass (61 route-table entries) | pass |
| End-to-end | `scripts/e2e-local.sh` | **141/141** | 118/118 |
| UI regression gate (Phase 4.6) | `ui_phase46.mjs`: 16 pages × 3 viewports, axe-core WCAG 2.0/2.1/2.2 A+AA, keyboard, theme | **0 violations**, 0 overflow, keyboard pass, light theme 0 violations | — |

## What these tests do not show

Passing software tests is **not** evidence of scientific accuracy. The scientific evidence is limited to what is in the flood, weather, heatwave and wildfire documents: one executed real-data evaluation (the FLD-001 event holdout, GRD domain) and three evaluations pending a live run.

## Demonstrations A–L

| Demo | Status | Evidence / blocker |
|---|---|---|
| A Production authentication | **Pending, owner action** | `prod_smoke.mjs`; the sign-in page was verified reachable |
| B Production connectivity | **Pending, owner action** | Same script: health, system status, bridge, schema |
| C Flood experiment reproduction | **Done** | Two identical GitHub runs (IoU 0.566) |
| D Operational preprocessing | **Done** (compatibility enforced) | `PHASE_4_5_TRAINING_INFERENCE_COMPATIBILITY.md` |
| E Independent flood validation | **Partial** | GRD event holdout done; RTC LOEO pending (`phase45` run) |
| F Model promotion | **Done: decision = no promotion** | `PHASE_4_5_MODEL_PROMOTION_DECISION.md`; mechanism tested |
| G Atmospheric forecasting | **Blocked** | Needs the `phase45` run (NODD + Open-Meteo access) |
| H Heatwave validation | **Blocked** | Same |
| I Wildfire validation | **Blocked** | Same (Planetary Computer) |
| J Job interruption recovery | **Done** (local PostgreSQL) | J09, J10, API tests |
| K Complete workflow | **Partial** | Locally: sign-in, the wizard, job submission and lifecycle (through the API), the results page and the reports list are exercised. Because the harness blocks providers, jobs end in an honest *failed* state, so a completed real-data analysis with report export has **not** been exercised. That needs production or live providers. |
| L Security / isolation | **Done** | RLS J13 + Phase 3 suites; e2e |
