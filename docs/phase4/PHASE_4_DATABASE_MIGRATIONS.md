# Phase 4 — Database Migrations

Files: `database/migrations/0007_phase4_earth_ai.sql`, `database/policies/0130_phase4_policies.sql`, `database/seeds/0004_phase4_model_catalogue.sql` (generated), tests `database/tests/rls_tests_phase4.sql`. Single-file upgrade for an existing Supabase project: `database/supabase_upgrade_to_phase4.sql` (contains Phase 2 → 4; verified from v0.3.0 and from the Phase 1 commit, applied twice, then all RLS suites).

## Changes

* Extended (not duplicated) Phase 1 tables: `scientific_models` (+objective, algorithm, phase), `model_versions` (+status `model_status`, features, hyperparameters, training dataset/date, validation metrics and scopes, compute, limitations, evidence; CHECK: validated status needs metrics + scope), `model_evaluations` (+experiment, dataset version, split, lead time, scopes, real_data, n, interval), `analysis_jobs` (+model id/version, progress message).
* New global catalogue: `model_artefacts` (format ∈ json, skops; SHA-256 check), `training_datasets`, `dataset_versions` (geography extent, GIST index), `scientific_experiments`, `validation_reports`.
* New organisation-scoped: `hazard_events` (type, kind ∈ observed / static_susceptibility / forecast / simulation / historical; forecasts need an issue time), `hazard_geometries` (GIST; organisation must match the event), `forecast_records` (generated lead time; valid ≥ issue; abstention rules), `forecast_uncertainty` (probability rules), `environmental_predictions`, `infrastructure_exposure_predictions` (organisation must match the asset), `analysis_configurations` (unique name per organisation, 64 KB limit).
* Function `hazards_for_asset(asset, since)` — SECURITY INVOKER (RLS applies), ≤ 50 km, ≤ 200 rows.
* Audit: inserts/updates/deletes on `hazard_events` and `analysis_configurations` written to `audit_logs`.
* Retention defaults: hazard events 180 d (saved jobs kept), forecast records 30 d, predictions 90 d, exposure predictions 90 d; `apply_retention()` extended.
* Fix: the 0006 retention constraint is `NOT VALID` so re-applying earlier migrations never fails on later rows.

## ERD (Phase 4 additions)

```mermaid
erDiagram
  scientific_models ||--o{ model_versions : has
  model_versions ||--o| model_artefacts : stores
  model_versions ||--o{ model_evaluations : evaluated_by
  scientific_experiments ||--o{ model_evaluations : produced
  training_datasets ||--o{ dataset_versions : versions
  dataset_versions ||--o{ model_evaluations : on
  organisations ||--o{ hazard_events : owns
  analysis_jobs ||--o{ hazard_events : creates
  hazard_events ||--o{ hazard_geometries : has
  organisations ||--o{ forecast_records : owns
  infrastructure_assets ||--o{ forecast_records : for
  forecast_records ||--o| forecast_uncertainty : has
  infrastructure_assets ||--o{ infrastructure_exposure_predictions : exposed
  hazard_events ||--o{ infrastructure_exposure_predictions : from
  forecast_records ||--o{ infrastructure_exposure_predictions : from
  organisations ||--o{ analysis_configurations : saves
  organisations ||--o{ environmental_predictions : owns
```

## Verification

`scripts/test-db.sh`: 28/28, 15/15, 29/29, **29/29** (Phase 4) and idempotent re-apply. `scripts/verify-upgrade.sh v0.3.0` and `scripts/verify-upgrade.sh 15ecf68`: pass.
