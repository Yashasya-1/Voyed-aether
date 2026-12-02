# Phase 3 — Database Migrations

Files:

- `database/migrations/0006_phase3_infrastructure_intelligence.sql`
- `database/policies/0120_phase3_policies.sql`
- `database/seeds/0003_phase3_infrastructure_catalogue.sql` (generated)
- `database/tests/rls_tests_phase3.sql` (29 tests)

**Existing Supabase project** (Phase 1 or Phase 2): run `database/supabase_upgrade_to_phase3.sql` once in the SQL editor. It is built by `scripts/build-supabase-upgrade.sh` and already includes the Phase 2 upgrade. Verified path: a Phase-1-only schema taken from git `15ecf68` → upgrade → re-run → RLS 28/28, 15/15 and 29/29.

## 1. Entity relationships (Phase 3 additions in bold)

```mermaid
erDiagram
  organisations ||--o{ infrastructure_assets : owns
  asset_categories ||--o{ infrastructure_assets : classifies
  infrastructure_assets ||--o{ ASSET_PARAMETERS : "engineering spec + provenance"
  infrastructure_assets ||--o| satellite_profiles : "spacecraft profile"
  infrastructure_assets ||--o{ ORBITAL_ELEMENT_SETS : "element history"
  infrastructure_assets ||--o{ OPERATIONAL_THRESHOLDS : limits
  infrastructure_assets ||--o{ VULNERABILITY_PARAMETERS : framework
  infrastructure_assets ||--o| MONITORING_CONFIGURATIONS : monitoring
  MONITORING_CONFIGURATIONS ||--o{ MONITORING_EXECUTIONS : runs
  MONITORING_EXECUTIONS ||--o{ THRESHOLD_EXCEEDANCE_EVENTS : finds
  OPERATIONAL_THRESHOLDS ||--o{ THRESHOLD_EXCEEDANCE_EVENTS : of
  infrastructure_assets ||--o{ EXPOSURE_RECORDS : "analysis history"
  infrastructure_assets ||--o{ alerts : raises
  OPERATIONAL_THRESHOLDS ||--o{ alerts : "threshold alert"
  ASSET_GROUPS ||--o{ ASSET_GROUP_MEMBERS : contains
  infrastructure_assets ||--o{ ASSET_GROUP_MEMBERS : "member of"
  infrastructure_assets ||--o{ ASSET_AUDIT_LOG : history
```

## 2. Changes

| Object | Change |
|---|---|
| Enums | `parameter_provenance`, `threshold_class`, `threshold_source` |
| `asset_categories` | + group code and label, geometry kinds, exposure variables, spec schema (JSONB), schema kind, functional, deprecated, maps_to |
| `infrastructure_assets` | + `geometry geography(Geometry,4326)` (GiST), `geometry_kind`, `asset_code` (unique per organisation), `operational_status`, `construction_date`, `responsible_person`, `monitoring_priority`, `updated_by`. A trigger keeps the Phase 1 `location` as `ST_PointOnSurface(geometry)` and back-fills geometry from Phase 1 rows |
| **`asset_parameters`** | key/value (num, text or JSON) + unit, provenance, source reference, uncertainty; unique (asset, key); checks: unknown ⇔ no value, cited provenance ⇒ reference |
| **`asset_groups`, `asset_group_members`** | same-organisation trigger |
| `satellite_profiles` | + operator, mission, launch date, status, orbit class, catalogue source; unique (organisation, NORAD); legacy mass/area/Cd columns marked deprecated |
| **`orbital_element_sets`** | OMM JSON + derived elements, unique (asset, epoch) |
| **`exposure_records`** | engine, version, mode, period, summary, result (JSONB), sources, overall class |
| **`operational_thresholds`** | see THR-001; source type and reference are NOT NULL; duration ≤ 7 days |
| **`vulnerability_parameters`** | see the framework doc; `validated` requires references |
| **`monitoring_configurations`, `monitoring_executions`, `threshold_exceedance_events`** | see the monitoring doc |
| `alerts` | + threshold_id, execution_id, dedup_key (partial unique index for open alerts), classification, occurrences, last_seen_at, details |
| **`asset_audit_log`** | written by the `SECURITY DEFINER` trigger `audit_asset_change` on assets, parameters, thresholds, monitoring, spacecraft and vulnerability: insert snapshot, update diff (geometry recorded as "changed"), delete |
| Organisation consistency | trigger `child_org_matches_asset` on every child table: the row's organisation must equal its asset's |
| Views / functions | `infrastructure_assets_v3` (security invoker; lat/lon + GeoJSON), `assets_in_bbox(w,s,e,n)` (≤ 400 deg², invoker), `register_asset(…)` (transactional, invoker) |
| Retention | allowed tables extended; `apply_retention()` replaced to cover the new tables; defaults: executions 90 d, exceedance events 365 d, exposure records 60 d |

## 3. Policies (0120)

- **Read** for `assets.read`; **write** for `assets.write`, on parameters, groups, members, element sets, thresholds, vulnerability and monitoring configurations.
- **Read-only for users** on exposure records, executions, exceedance events and the audit log. Only the service role writes them.
- **Column grants:**
  - users cannot change an asset's `organisation_id` or `created_by` (Q05);
  - monitoring bookkeeping columns are service-only (Q12);
  - alerts can only be acknowledged (Q22), and only in the acting user's own name (Q20).
- `register_asset` and `assets_in_bbox` are granted to `authenticated` only.

## 4. Tests

Phase 3 RLS suite: **29/29**.

- **Q01–Q15:** registration, geometry derivation, cross-organisation isolation, organisation-move prevention, parameter and threshold checks, writes users cannot make, audit, bbox.
- **Q16–Q26:** alert deduplication, viewer and analyst limits, acknowledgement rules, group isolation, organisation B isolation, super admin.
- **Q27–Q29:** transactional registration, atomicity, cross-organisation RPC.

Phase 1 (28/28) and Phase 2 (15/15) suites still pass. `db-apply.sh` re-applies idempotently.
