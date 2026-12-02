# Phase 2 — Database Changes

Files: `database/migrations/0005_phase2_scientific_data.sql`, `database/policies/0110_phase2_policies.sql`, `database/seeds/0002_phase2_catalogue.sql`, tests `database/tests/rls_tests_phase2.sql`. For an **existing Phase 1 Supabase project**, run the single file `database/supabase_phase2_upgrade.sql` in the SQL editor (idempotent; verified on a Phase-1-only database, then re-run, then 28/28 + 15/15 RLS tests).

## 1. Schema

| Change | Purpose |
|---|---|
| Profiles back-fill | Creates `profiles` rows for auth users that existed before the trigger (observed on the live project). |
| Enums `observation_kind`, `index_status` | Same vocabulary as `aether_ingest.model`. |
| `environmental_observations` + `kind`, `index_status`, `quality_flags`, `source_dataset` | Provenance per value. |
| `forecasts` + `model`, generated `lead_time_hours` | Distinguish forecast models and lead time. |
| `scientific_datasets` + `organisation_id`, `format`, `crs`, `resolution`, `bytes`, `storage_bucket`, `expires_at` | Raster outputs in object storage. |
| **new** `ingestion_runs` | One row per upstream request (service role writes). |
| **new** `data_quality_reports` | Per-retrieval quality summaries (rejected records, missing variables, freshness). |
| **new** `satellite_catalogue` | NORAD ID, name, OMM elements, epoch, derived parameters. |
| **new** `environmental_detections` | ENV-001 / SW-001 outputs (org-scoped or global). |
| **new** `data_retention_policies` + `public.apply_retention()` | Retention by table; service-role only. |
| `analysis_jobs` + `title`, `saved`, `request_area` (geography), `result_bytes` | Workspace save/rename and bounded results. |

## 2. Security (RLS + column grants)

- `ingestion_runs`, `data_quality_reports`: select for super admins only; no user writes.
- `satellite_catalogue`: readable by all authenticated users; writes service-role only.
- `environmental_detections`: select where `organisation_id` is null or the user is a member; no user writes (P08 asserts `insufficient_privilege`).
- `analysis_jobs`: `revoke update` then `grant update (title, saved)` — users can rename/save their own organisation's jobs but **cannot** change `status`, results or ownership (P06, P07, P09). Phase 1 test T17 now accepts either "0 rows" or `insufficient_privilege`.
- Storage bucket `scientific-rasters` (private) with org-prefixed object paths.
- `0100_row_level_security.sql` gained explicit `grant` statements because new Supabase projects no longer auto-grant Data API access to `authenticated`.

## 3. Retention defaults (seed)

| Table | Days | Rule |
|---|---|---|
| environmental_observations | 90 | all |
| ingestion_runs | 30 | all |
| data_quality_reports | 30 | all |
| forecasts | 30 | all |
| scientific_datasets | 14 | all (object files expire with row) |
| analysis_jobs | 30 | **unsaved only** — saved analyses are kept (P14) |

`apply_retention()` must be invoked by a scheduler (Supabase `pg_cron` on the free tier, or the API on start-up). Phase 2 does not schedule it automatically; documented in the deployment guide.

## 4. Test results

Local PostgreSQL 16 + PostGIS with the Supabase stub: Phase 1 suite **28/28**, Phase 2 suite **15/15**, idempotent re-apply OK. Upgrade path (Phase 1 DB → upgrade bundle → re-run): **28/28** and **15/15** (note: the Phase 1 suite assumes no dev-seed organisations exist; with `0900_dev_only_organisations.sql` applied, T25's organisation count differs — test-harness assumption, not a policy failure).
