# Database

PostgreSQL (Supabase) with PostGIS in the `extensions` schema. Security helpers live in `private`
(not exposed by the Data API). Every `public` table has RLS enabled; `anon` has no privileges.

## Entity-relationship diagram

```mermaid
erDiagram
  auth_users ||--|| profiles : "1:1 (trigger)"
  profiles ||--o{ organisation_memberships : has
  organisations ||--o{ organisation_memberships : has
  role_permissions }o--|| organisation_memberships : "role → permissions"
  organisations ||--o{ infrastructure_assets : owns
  asset_categories ||--o{ infrastructure_assets : classifies
  infrastructure_assets ||--o{ asset_specifications : has
  infrastructure_assets ||--o{ asset_vulnerabilities : has
  infrastructure_assets ||--o{ asset_incidents : has
  infrastructure_assets ||--o| satellite_profiles : "orbital assets"
  organisations ||--o{ analysis_jobs : runs
  profiles ||--o{ analysis_jobs : submits
  model_versions ||--o{ analysis_jobs : uses
  analysis_jobs ||--o{ analysis_results : produces
  infrastructure_assets ||--o{ risk_assessments : assessed
  analysis_jobs ||--o{ risk_assessments : produces
  organisations ||--o{ reports : stores
  organisations ||--o{ alerts : receives
  infrastructure_assets ||--o{ alerts : concerns
  scientific_models ||--o{ model_versions : versions
  model_versions ||--o{ model_evaluations : evaluated
  data_sources ||--o{ scientific_datasets : provides
  data_sources ||--o{ environmental_observations : provides
  data_sources ||--o{ orbital_observations : provides
  data_sources ||--o{ environmental_events : provides
  data_sources ||--o{ forecasts : provides
  organisations ||--o{ audit_logs : "scoped to"
```

## Tables

| Group | Tables | Scope |
|---|---|---|
| Identity & tenancy | `profiles`, `organisations`, `organisation_memberships`, `role_permissions` | Profiles visible to self, co-members, super admin |
| Infrastructure | `asset_categories`, `infrastructure_assets` (+ view `infrastructure_assets_geo`), `asset_specifications`, `asset_vulnerabilities`, `asset_incidents`, `satellite_profiles` | Organisation |
| Scientific reference | `data_sources`, `scientific_datasets`, `environmental_observations`, `orbital_observations`, `environmental_events`, `forecasts`, `scientific_models`, `model_versions`, `model_evaluations` | Read: any signed-in user; write: service role only |
| Processing | `analysis_jobs`, `analysis_results`, `risk_assessments` | Organisation; status changes by worker only |
| Outputs | `reports`, `alerts` | Organisation |
| Operations | `audit_logs` (org admin of org / super admin), `system_health` (super admin) | |

Every observation, forecast, event, result and alert row carries `data_class`
(`observed | forecast | historical | simulated | derived`).

`risk_assessments.score` is an **ordinal index** with a mandatory `score_definition`; it is never a
probability (see [risk-methodology.md](risk-methodology.md)).

## Permissions

| Permission | org_admin | analyst | viewer |
|---|:-:|:-:|:-:|
| org.read, assets.read, reports.read, alerts.read | ✓ | ✓ | ✓ |
| assets.write, analyses.run, reports.write, datasets.read | ✓ | ✓ | |
| members.manage, monitoring.configure, alerts.manage, audit.read | ✓ | | |

Super administrators bypass organisation scoping through `private.is_super_admin()` in each policy.

## Functions

- `private.is_super_admin()`, `private.is_org_member(org)`, `private.has_org_permission(org, perm)` —
  `SECURITY DEFINER`, `search_path=''`, answer only about `auth.uid()`.
- `public.assets_within_radius(lat, lon, radius_m)` — `SECURITY INVOKER` spatial query (RLS applies).
- `public.cancel_analysis_job(id)` — the only user path to change a job.
- `public.claim_next_analysis_job(worker)` — service role only; `FOR UPDATE SKIP LOCKED`.

## Testing

`./scripts/test-db.sh` creates a disposable local PostgreSQL+PostGIS cluster, applies a Supabase
emulation stub, all migrations, policies and seeds, then runs `database/tests/rls_tests.sql`
(28 assertions) and re-applies everything to prove idempotency.
