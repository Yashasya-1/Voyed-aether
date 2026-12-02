# Phase 2 — Initial audit of the Phase 0/1 implementation

Date: 2026-12-02 · Auditor: build session · Baseline: git commit `15ecf68` ("Phase 1 checkpoint (v0.1.0) before Phase 2"),
plus a full directory copy at `voyed-aether-phase1-checkpoint/` in the build workspace.

## 1. Baseline test status (before any Phase 2 change)

| Suite | Result |
|---|---|
| `ruff check .` | clean |
| Engines + worker (pytest) | 31 passed |
| API (pytest) | 33 passed |
| PostgreSQL + PostGIS migrations, RLS | 28/28 assertions, idempotent |
| Web unit tests (vitest) | 31 passed |

All Phase 1 functionality was working at the checkpoint.

## 2. Architecture review

| Area | Finding | Severity | Action in Phase 2 |
|---|---|---|---|
| Data classes | `data_class` enum (`observed/forecast/historical/simulated/derived`) cannot express *satellite-derived*, *model output* or *reanalysis*, nor index status (real-time estimate / provisional / definitive). SWPC Kp was labelled plainly `observed` although it is a real-time estimate. | Medium (scientific labelling) | New `observation_kind` and `index_status` fields in the standard internal representation and database; existing enum kept for compatibility. |
| Acquisition | Upstream fetching was embedded in individual routers with an in-memory cache; no per-provider adapter contract, no rate limiting, no persistent ingestion log, no unit/timestamp standardisation layer. | High (Phase 2 core) | New `aether_ingest` adapter framework (§3 of the Phase 2 spec). |
| Source status | Upstream status lived only in process memory, so a restart lost it and the dashboard could not show "last successful retrieval". | Medium | `ingestion_runs` table; source status derived only from recorded successful retrievals. |
| Background work | The worker requires a separate always-on process; the documented free host (Render free) has no background workers and spins down when idle. | High (deployment honesty) | Bounded in-process job executor in the API as the on-demand alternative; no claim of continuous monitoring. |
| API limits | No request-size limits, geographic bounds, pagination or rate limiting. | Medium (security/cost) | Validation of bbox area, period length, variable count; pagination; per-user concurrency limit. |
| Supabase grants | New Supabase projects may not auto-grant Data API access to new tables; signed-in users then read nothing (observed on the user's project on 2026-12-02). | High | Already fixed: explicit grants added to `0100_row_level_security.sql`. Re-verified by the RLS suite. |
| Profiles for pre-existing users | Users created in Supabase **before** the schema was applied have no `profiles` row (the trigger only fires on insert). Observed on the user's project. | Medium | Migration 0005 back-fills profiles for all existing `auth.users`. |
| Login diagnostics | Unknown Supabase sign-in errors produced a generic message with no server-side trace. | Low | Server-side logging of error code/status added (never sent to the browser). |
| CSP / MFA | Not implemented (documented Phase 8 items). | Known | Unchanged; remains in known limitations. |

## 3. Placeholder and demonstration data inventory

| Location | Content | Status |
|---|---|---|
| `database/seeds/0900_dev_only_organisations.sql` | `[DEV]` organisations and one fixture asset | Clearly labelled; never applied by default |
| `engines/tests/test_orbital.py`, `services/api/tests/*` | ISS-like element set marked "TEST FIXTURE" | Tests only |
| `tests/e2e/fake_supabase.py` | Supabase test double | Tests only |
| Web UI | No placeholder measurements; not-implemented modules render a status page | Correct |

No fabricated observation was found in any runtime code path.

## 4. Incomplete modules at the checkpoint
Solar Observatory, solar wind/IMF, X-ray, particles, Dst, all Earth atmospheric and EO modules, Scientific
Workspace, Dataset Explorer, analysis job submission UI, data-source monitoring with real status, globe
scientific layers. These are the Phase 2 scope.

## 5. Security review
- Tenant isolation: verified by the 28 RLS assertions; unchanged by Phase 2 except new tables, which receive
  their own policies and tests.
- Secrets: service-role key confined to API/worker; client bundle scan in CI.
- New Phase 2 credentials (FIRMS MAP_KEY, Earthdata) must be server-side only and never echoed by
  diagnostics — enforced in the adapter configuration layer.

## 6. Environment constraint discovered at the start of Phase 2
Every scientific provider host is blocked from the build workspace (HTTP 000 / proxy 403 for NOAA, NASA,
CelesTrak, Open-Meteo, AWS Open Data, Kyoto, GFZ). Consequences:
- Adapters are developed against formats verified from official documentation and live responses retrieved
  through a separate read-only web tool, and tested with **labelled fixtures**.
- Real-data demonstrations A–F are implemented as `scripts/run_demonstrations.py` and must be executed once
  network access is available. Phase 2 is **not** marked scientifically validated until they run.
