-- Voyed Aether — Phase 2 upgrade for an EXISTING Phase 1 Supabase project.
-- Paste into Supabase → SQL Editor and Run once (safe to re-run; every statement is idempotent).
-- Order: Phase 1 grants (re-applied, picks up grants added since Phase 1) → 0005 schema → 0110 policies → 0002 catalogue seed.
-- Contains no secrets. Generated from database/{policies,migrations,seeds}; edit those, not this file.

-- ===================== database/policies/0100_row_level_security.sql =====================
-- =============================================================================
-- Voyed Aether — Row-level security policies (apply after all migrations)
--
-- Principles
--   * RLS is enabled on EVERY table in `public`. No table is readable by `anon`.
--   * Organisation-scoped rows are visible only to members of that organisation
--     (or a super administrator). Writes require a named permission from
--     public.role_permissions, evaluated by private.has_org_permission().
--   * Scientific reference data (observations, models, data sources) is
--     readable by any authenticated user and writable only by the service
--     role (the backend ingest pipeline), which bypasses RLS.
--   * Policies are idempotent: each is dropped and recreated.
-- =============================================================================

-- Explicit grants. Newer Supabase projects may not auto-grant Data API access to
-- new tables; without these, signed-in users cannot read anything. RLS below
-- still restricts every row.
grant usage on schema public to authenticated, service_role;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to authenticated, service_role;
grant execute on all functions in schema public to authenticated, service_role;
grant usage on schema private, extensions to authenticated, service_role;
grant execute on all functions in schema private to authenticated, service_role;
revoke execute on function public.claim_next_analysis_job(text) from authenticated, anon, public;
alter default privileges in schema public grant select, insert, update, delete on tables to authenticated;
alter default privileges in schema public grant all on tables to service_role;

-- Belt and braces: the anonymous role gets nothing in public.
revoke all on all tables in schema public from anon;
revoke all on all sequences in schema public from anon;
alter default privileges in schema public revoke all on tables from anon;

do $$
declare t text;
begin
  foreach t in array array[
    'profiles','organisations','organisation_memberships','role_permissions','asset_categories',
    'infrastructure_assets','asset_specifications','asset_vulnerabilities','asset_incidents',
    'satellite_profiles','data_sources','scientific_datasets','environmental_observations',
    'orbital_observations','environmental_events','forecasts','scientific_models','model_versions',
    'model_evaluations','analysis_jobs','analysis_results','risk_assessments','reports','alerts',
    'audit_logs','system_health']
  loop
    execute format('alter table public.%I enable row level security', t);
    -- FORCE is deliberately not used: SECURITY DEFINER helpers owned by the
    -- migration role must read memberships without re-entering these policies.
  end loop;
end $$;

-- ---------------------------------------------------------------- profiles
drop policy if exists profiles_select on public.profiles;
create policy profiles_select on public.profiles for select to authenticated
using (
  id = (select auth.uid())
  or (select private.is_super_admin())
  or exists (
    select 1 from public.organisation_memberships mine
    join public.organisation_memberships theirs on theirs.organisation_id = mine.organisation_id
    where mine.user_id = (select auth.uid()) and theirs.user_id = profiles.id
  )
);
drop policy if exists profiles_update_self on public.profiles;
create policy profiles_update_self on public.profiles for update to authenticated
using (id = (select auth.uid()) or (select private.is_super_admin()))
with check (id = (select auth.uid()) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- organisations
drop policy if exists organisations_select on public.organisations;
create policy organisations_select on public.organisations for select to authenticated
using ((select private.is_org_member(id)) or (select private.is_super_admin()));
drop policy if exists organisations_super_admin_write on public.organisations;
create policy organisations_super_admin_write on public.organisations for all to authenticated
using ((select private.is_super_admin())) with check ((select private.is_super_admin()));

-- ---------------------------------------------------------------- memberships
drop policy if exists memberships_select on public.organisation_memberships;
create policy memberships_select on public.organisation_memberships for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));
drop policy if exists memberships_manage on public.organisation_memberships;
create policy memberships_manage on public.organisation_memberships for all to authenticated
using ((select private.has_org_permission(organisation_id, 'members.manage')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'members.manage')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- catalogues
drop policy if exists role_permissions_read on public.role_permissions;
create policy role_permissions_read on public.role_permissions for select to authenticated using (true);
drop policy if exists asset_categories_read on public.asset_categories;
create policy asset_categories_read on public.asset_categories for select to authenticated using (true);

-- ---------------------------------------------------------------- assets
drop policy if exists assets_select on public.infrastructure_assets;
create policy assets_select on public.infrastructure_assets for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));
drop policy if exists assets_insert on public.infrastructure_assets;
create policy assets_insert on public.infrastructure_assets for insert to authenticated
with check (
  ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
  and created_by = (select auth.uid())
);
drop policy if exists assets_update on public.infrastructure_assets;
create policy assets_update on public.infrastructure_assets for update to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()));
-- Assets are archived, not deleted; only super admins may hard-delete.
drop policy if exists assets_delete on public.infrastructure_assets;
create policy assets_delete on public.infrastructure_assets for delete to authenticated
using ((select private.is_super_admin()));

-- Child tables inherit access from their parent asset.
do $$
declare t text;
begin
  foreach t in array array['asset_specifications','asset_vulnerabilities','asset_incidents'] loop
    execute format('drop policy if exists %1$s_select on public.%1$I', t);
    execute format($p$create policy %1$s_select on public.%1$I for select to authenticated using (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.read')) or (select private.is_super_admin()))))$p$, t);
    execute format('drop policy if exists %1$s_write on public.%1$I', t);
    execute format($p$create policy %1$s_write on public.%1$I for all to authenticated using (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.write')) or (select private.is_super_admin()))))
      with check (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.write')) or (select private.is_super_admin()))))$p$, t);
  end loop;
end $$;

drop policy if exists satellite_profiles_select on public.satellite_profiles;
create policy satellite_profiles_select on public.satellite_profiles for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));
drop policy if exists satellite_profiles_write on public.satellite_profiles;
create policy satellite_profiles_write on public.satellite_profiles for all to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- shared scientific reference data
do $$
declare t text;
begin
  foreach t in array array['data_sources','scientific_datasets','environmental_observations',
    'orbital_observations','environmental_events','forecasts','scientific_models','model_versions','model_evaluations'] loop
    execute format('drop policy if exists %1$s_read on public.%1$I', t);
    execute format('create policy %1$s_read on public.%1$I for select to authenticated using (true)', t);
    -- No insert/update/delete policies: only the service role (bypasses RLS) writes.
  end loop;
end $$;

-- ---------------------------------------------------------------- analysis jobs & results
drop policy if exists analysis_jobs_select on public.analysis_jobs;
create policy analysis_jobs_select on public.analysis_jobs for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));
drop policy if exists analysis_jobs_insert on public.analysis_jobs;
create policy analysis_jobs_insert on public.analysis_jobs for insert to authenticated
with check (
  (select private.has_org_permission(organisation_id, 'analyses.run'))
  and user_id = (select auth.uid())
  and status = 'queued' and started_at is null and finished_at is null and worker_id is null
);
-- No UPDATE/DELETE policy: status transitions are made by the worker (service role)
-- or by public.cancel_analysis_job().

drop policy if exists analysis_results_select on public.analysis_results;
create policy analysis_results_select on public.analysis_results for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

drop policy if exists risk_assessments_select on public.risk_assessments;
create policy risk_assessments_select on public.risk_assessments for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- reports & alerts
drop policy if exists reports_select on public.reports;
create policy reports_select on public.reports for select to authenticated
using ((select private.has_org_permission(organisation_id, 'reports.read')) or (select private.is_super_admin()));
drop policy if exists reports_insert on public.reports;
create policy reports_insert on public.reports for insert to authenticated
with check ((select private.has_org_permission(organisation_id, 'reports.write')) and created_by = (select auth.uid()));

drop policy if exists alerts_select on public.alerts;
create policy alerts_select on public.alerts for select to authenticated
using ((select private.has_org_permission(organisation_id, 'alerts.read')) or (select private.is_super_admin()));
drop policy if exists alerts_acknowledge on public.alerts;
create policy alerts_acknowledge on public.alerts for update to authenticated
using ((select private.has_org_permission(organisation_id, 'alerts.manage')))
with check ((select private.has_org_permission(organisation_id, 'alerts.manage')));

-- ---------------------------------------------------------------- audit & health
drop policy if exists audit_logs_select on public.audit_logs;
create policy audit_logs_select on public.audit_logs for select to authenticated
using ((select private.is_super_admin())
       or (organisation_id is not null and (select private.has_org_permission(organisation_id, 'audit.read'))));

drop policy if exists system_health_select on public.system_health;
create policy system_health_select on public.system_health for select to authenticated
using ((select private.is_super_admin()));

-- ---------------------------------------------------------------- storage (Supabase only)
-- Reports bucket: objects are stored under '<organisation_id>/<report_id>.pdf'.
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'storage')
     and exists (select 1 from information_schema.tables where table_schema = 'storage' and table_name = 'buckets') then
    insert into storage.buckets (id, name, public) values ('reports', 'reports', false) on conflict (id) do nothing;
    execute 'drop policy if exists reports_bucket_read on storage.objects';
    execute $p$create policy reports_bucket_read on storage.objects for select to authenticated using (
      bucket_id = 'reports' and (select private.has_org_permission(((storage.foldername(name))[1])::uuid, 'reports.read')))$p$;
    execute 'drop policy if exists reports_bucket_write on storage.objects';
    execute $p$create policy reports_bucket_write on storage.objects for insert to authenticated with check (
      bucket_id = 'reports' and (select private.has_org_permission(((storage.foldername(name))[1])::uuid, 'reports.write')))$p$;
  end if;
end $$;

-- ===================== database/migrations/0005_phase2_scientific_data.sql =====================
-- =============================================================================
-- Voyed Aether — Migration 0005 (Phase 2): scientific data acquisition, detections,
-- ingestion logs, data quality, satellite catalogue, saved analyses, retention.
-- Idempotent. Existing tables are extended, never dropped.
-- =============================================================================

-- Back-fill profiles for users created before 0002 was applied (observed on a live project).
insert into public.profiles (id, email)
select u.id, u.email from auth.users u
on conflict (id) do nothing;

do $$ begin
  create type public.observation_kind as enum ('direct_observation', 'satellite_derived', 'model_output', 'forecast', 'reanalysis', 'derived_index', 'simulated');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.index_status as enum ('realtime_estimate', 'provisional', 'definitive', 'not_applicable');
exception when duplicate_object then null; end $$;

-- ---------------------------------------------------------------- observations: finer provenance
alter table public.environmental_observations
  add column if not exists observation_kind public.observation_kind,
  add column if not exists index_status public.index_status not null default 'not_applicable',
  add column if not exists platform text,
  add column if not exists issued_at timestamptz;
comment on column public.environmental_observations.observation_kind is
  'What the value physically is (measurement, satellite retrieval, model output, forecast, reanalysis, derived index, simulated).';

alter table public.forecasts
  add column if not exists model text,
  add column if not exists lead_time_hours double precision generated always as (extract(epoch from (valid_at - issued_at)) / 3600.0) stored;

-- ---------------------------------------------------------------- datasets: raster metadata (files live in object storage)
alter table public.scientific_datasets
  add column if not exists organisation_id uuid references public.organisations (id) on delete cascade,  -- null = platform-wide
  add column if not exists format text,
  add column if not exists crs text,
  add column if not exists resolution_m double precision,
  add column if not exists bytes bigint check (bytes >= 0),
  add column if not exists storage_bucket text,
  add column if not exists observation_kind public.observation_kind,
  add column if not exists expires_at timestamptz;
create index if not exists scientific_datasets_org_idx on public.scientific_datasets (organisation_id);
create index if not exists scientific_datasets_extent_gix on public.scientific_datasets using gist (spatial_extent);

-- ---------------------------------------------------------------- ingestion log & data quality
create table if not exists public.ingestion_runs (
  id            bigint generated always as identity primary key,
  source_id     text not null references public.data_sources (id),
  url           text,                               -- credentials redacted before storage
  started_at    timestamptz not null default now(),
  latency_ms    double precision,
  status        text not null check (status in ('ok', 'failed', 'cached', 'rate_limited', 'skipped_no_credentials')),
  http_status   integer,
  bytes         bigint,
  records       integer,
  error         text,
  data_time_latest timestamptz,                     -- newest valid time in the payload, when known
  trigger       text not null default 'on_demand' check (trigger in ('on_demand', 'manual', 'scheduled', 'diagnostic')),
  triggered_by  uuid references public.profiles (id) on delete set null
);
create index if not exists ingestion_runs_source_time_idx on public.ingestion_runs (source_id, started_at desc);

create table if not exists public.data_quality_reports (
  id             bigint generated always as identity primary key,
  run_id         bigint references public.ingestion_runs (id) on delete cascade,
  source_id      text not null references public.data_sources (id),
  created_at     timestamptz not null default now(),
  records        integer,
  rejected       integer,
  missing_fraction double precision check (missing_fraction between 0 and 1),
  checks         jsonb not null default '{}'::jsonb
);
create index if not exists data_quality_reports_source_idx on public.data_quality_reports (source_id, created_at desc);

-- ---------------------------------------------------------------- satellite catalogue metadata
create table if not exists public.satellite_catalogue (
  norad_id          integer primary key,
  object_name       text not null,
  object_id         text,
  latest_epoch      timestamptz,
  inclination_deg   double precision,
  period_min        double precision,
  apogee_km         double precision,
  perigee_km        double precision,
  source_id         text references public.data_sources (id),
  updated_at        timestamptz not null default now()
);
create index if not exists satellite_catalogue_name_idx on public.satellite_catalogue (lower(object_name));

-- ---------------------------------------------------------------- detections (ENV-001 / SW-001)
create table if not exists public.environmental_detections (
  id               uuid primary key default extensions.gen_random_uuid(),
  event_key        text not null,                    -- deterministic engine event_id
  organisation_id  uuid references public.organisations (id) on delete cascade,  -- null = platform-wide (e.g. global space weather)
  job_id           uuid references public.analysis_jobs (id) on delete cascade,
  engine           text not null,
  engine_version   text not null,
  event_type       text not null,
  level            text,
  location         extensions.geography(Point, 4326),
  area             extensions.geography(Polygon, 4326),
  period_start     timestamptz not null,
  period_end       timestamptz not null,
  methodology      text not null,
  threshold        jsonb not null default '{}'::jsonb,
  measurements     jsonb not null default '{}'::jsonb,
  source_datasets  text[] not null default '{}',
  data_quality     jsonb not null default '{}'::jsonb,
  limitations      text[] not null default '{}',
  created_at       timestamptz not null default now(),
  check (period_end >= period_start),
  unique (event_key, organisation_id, job_id)
);
create index if not exists environmental_detections_org_time_idx on public.environmental_detections (organisation_id, period_start desc);
create index if not exists environmental_detections_loc_gix on public.environmental_detections using gist (location);

-- ---------------------------------------------------------------- saved analyses
alter table public.analysis_jobs
  add column if not exists title text check (char_length(title) <= 200),
  add column if not exists saved boolean not null default false,
  add column if not exists request_area extensions.geography(Polygon, 4326),
  add column if not exists result_bytes bigint;

-- ---------------------------------------------------------------- retention
create table if not exists public.data_retention_policies (
  table_name    text primary key check (table_name in ('environmental_observations', 'ingestion_runs', 'data_quality_reports', 'forecasts', 'scientific_datasets', 'analysis_jobs')),
  retain_days   integer not null check (retain_days between 1 and 3650),
  only_unsaved  boolean not null default false,       -- analysis_jobs: never delete jobs a user saved
  updated_at    timestamptz not null default now()
);

create or replace function public.apply_retention()
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare p record; n bigint; out jsonb := '{}'::jsonb;
begin
  for p in select * from public.data_retention_policies loop
    if p.table_name = 'environmental_observations' then
      delete from public.environmental_observations where retrieved_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'ingestion_runs' then
      delete from public.ingestion_runs where started_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'data_quality_reports' then
      delete from public.data_quality_reports where created_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'forecasts' then
      delete from public.forecasts where issued_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'scientific_datasets' then
      delete from public.scientific_datasets where coalesce(expires_at, retrieved_at + make_interval(days => p.retain_days)) < now();
    elsif p.table_name = 'analysis_jobs' then
      delete from public.analysis_jobs where queued_at < now() - make_interval(days => p.retain_days) and (not p.only_unsaved or saved = false);
    end if;
    get diagnostics n = row_count;
    out := out || jsonb_build_object(p.table_name, n);
  end loop;
  return out;
end;
$$;
revoke all on function public.apply_retention() from public, anon, authenticated;

-- ===================== database/policies/0110_phase2_policies.sql =====================
-- =============================================================================
-- Voyed Aether — Phase 2 row-level security (applied after 0100)
-- =============================================================================

grant select, insert, update, delete on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue,
  public.environmental_detections, public.data_retention_policies to authenticated;
grant all on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue, public.environmental_detections,
  public.data_retention_policies to service_role;
revoke all on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue, public.environmental_detections,
  public.data_retention_policies from anon;

do $$
declare t text;
begin
  foreach t in array array['ingestion_runs','data_quality_reports','satellite_catalogue','environmental_detections','data_retention_policies'] loop
    execute format('alter table public.%I enable row level security', t);
  end loop;
end $$;

-- Operations data: super administrators only (writes by the API's service role).
drop policy if exists ingestion_runs_select on public.ingestion_runs;
create policy ingestion_runs_select on public.ingestion_runs for select to authenticated using ((select private.is_super_admin()));
drop policy if exists data_quality_reports_select on public.data_quality_reports;
create policy data_quality_reports_select on public.data_quality_reports for select to authenticated using ((select private.is_super_admin()));
drop policy if exists retention_select on public.data_retention_policies;
create policy retention_select on public.data_retention_policies for select to authenticated using ((select private.is_super_admin()));
drop policy if exists retention_write on public.data_retention_policies;
create policy retention_write on public.data_retention_policies for all to authenticated
  using ((select private.is_super_admin())) with check ((select private.is_super_admin()));

-- Public orbital metadata: readable by any signed-in user.
drop policy if exists satellite_catalogue_read on public.satellite_catalogue;
create policy satellite_catalogue_read on public.satellite_catalogue for select to authenticated using (true);

-- Detections: platform-wide rows (organisation_id is null) visible to all signed-in users;
-- organisation rows only to members. No user writes (engines write via service role).
drop policy if exists environmental_detections_select on public.environmental_detections;
create policy environmental_detections_select on public.environmental_detections for select to authenticated
using (organisation_id is null or (select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

-- Datasets: replace the Phase 1 "everyone reads everything" policy now that datasets can be organisation-private.
drop policy if exists scientific_datasets_read on public.scientific_datasets;
create policy scientific_datasets_read on public.scientific_datasets for select to authenticated
using (organisation_id is null or (select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

-- Saved analyses: members may rename/save their organisation's jobs, but only those two columns.
revoke update on public.analysis_jobs from authenticated;
grant update (title, saved) on public.analysis_jobs to authenticated;
drop policy if exists analysis_jobs_save on public.analysis_jobs;
create policy analysis_jobs_save on public.analysis_jobs for update to authenticated
using ((select private.has_org_permission(organisation_id, 'analyses.run')))
with check ((select private.has_org_permission(organisation_id, 'analyses.run')));

-- Raster object storage (Supabase only): '<organisation_id>/<job_id>/<file>' or 'platform/<…>'.
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'storage' and table_name = 'buckets') then
    insert into storage.buckets (id, name, public, file_size_limit) values ('scientific-rasters', 'scientific-rasters', false, 52428800)
      on conflict (id) do nothing;
    execute 'drop policy if exists rasters_read on storage.objects';
    execute $p$create policy rasters_read on storage.objects for select to authenticated using (
      bucket_id = 'scientific-rasters' and (
        (storage.foldername(name))[1] = 'platform'
        or (select private.is_org_member(((storage.foldername(name))[1])::uuid))))$p$;
  end if;
end $$;

-- ===================== database/seeds/0002_phase2_catalogue.sql =====================
-- Phase 2 reference catalogue (metadata only; safe for production).
-- verified_on = date the response FORMAT was checked against official documentation or a live response.
-- Operational status is NEVER taken from this table: it is derived from successful rows in ingestion_runs.

insert into public.data_sources (id, name, provider, endpoint, documentation_url, authentication, licence, update_frequency, data_formats, verified_on, integration_status, notes) values
('noaa-swpc', 'SWPC real-time products (Kp, solar wind, IMF, GOES X-ray/protons, flares, alerts, scales)', 'NOAA SWPC', 'https://services.swpc.noaa.gov/',
  'https://www.swpc.noaa.gov/products-and-data', 'none', 'US Government work (public domain in the US)', '1 min – 3 h', array['json'], date '2026-12-02', 'experimental',
  'Formats verified against live responses 2026-12-02. Kp is a real-time estimate; solar wind/IMF from the active L1 spacecraft.'),
('gfz-kp', 'Kp index (definitive/nowcast)', 'GFZ Potsdam', 'https://kp.gfz.de/app/json/', 'https://kp.gfz.de/en/data', 'none', 'CC BY 4.0 — cite Matzka et al. 2021',
  '3-hourly; definitive monthly', array['json'], date '2026-12-02', 'experimental', 'Official definitive Kp; used for historical classification (demo D).'),
('wdc-kyoto-dst', 'Dst index', 'WDC for Geomagnetism, Kyoto', 'https://wdc.kugi.kyoto-u.ac.jp/', 'https://wdc.kugi.kyoto-u.ac.jp/dstdir/', 'none',
  'WDC Kyoto policy — check before commercial redistribution', 'hourly', array['html'], date '2026-12-02', 'experimental', 'Final → provisional → real-time fallback.'),
('nasa-sdo', 'SDO latest AIA/HMI images', 'NASA GSFC (SDO)', 'https://sdo.gsfc.nasa.gov/assets/img/latest/', 'https://sdo.gsfc.nasa.gov/data/', 'none',
  'NASA imagery; credit NASA/SDO and AIA/HMI teams', '~15 min', array['jpeg'], date '2026-12-02', 'experimental', 'Browse images, not calibrated science data.'),
('open-meteo', 'Open-Meteo forecast (GFS, ECMWF IFS, best-match) and ERA5 archive', 'Open-Meteo.com', 'https://api.open-meteo.com/v1/', 'https://open-meteo.com/en/docs',
  'none', 'CC BY 4.0; free API non-commercial only', 'model dependent', array['json'], date '2026-12-02', 'experimental',
  'Model output, not observations. Commercial use requires a paid plan.'),
('nasa-power', 'NASA POWER daily point data', 'NASA LaRC POWER', 'https://power.larc.nasa.gov/api/temporal/daily/point', 'https://power.larc.nasa.gov/docs/', 'none',
  'NASA open data', 'daily (several days latency)', array['json'], date '2026-12-02', 'experimental', 'MERRA-2 reanalysis + CERES satellite radiation; climatology baseline since 1981.'),
('earth-search-s2', 'Sentinel-2 L2A via Earth Search STAC', 'Element 84 / AWS Open Data', 'https://earth-search.aws.element84.com/v1', 'https://element84.com/earth-search/', 'none',
  'Copernicus Sentinel data — free and open, attribution required', '~5-day revisit', array['cog'], date '2026-12-02', 'experimental', 'Regional windowed reads only.')
on conflict (id) do update set name = excluded.name, endpoint = excluded.endpoint, documentation_url = excluded.documentation_url, licence = excluded.licence,
  verified_on = excluded.verified_on, integration_status = excluded.integration_status, notes = excluded.notes;

update public.data_sources set integration_status = 'experimental', authentication = 'api_key (FIRMS MAP_KEY)',
  notes = 'Adapter implemented; requires FIRMS_MAP_KEY on the API server. Not verified live (no key in build environment).'
where id = 'nasa-firms';

insert into public.scientific_models (id, name, engine, description, methodology, status, references_) values
('AETHER-ENV-001', 'Environmental intelligence (initial)', 'atmospheric', 'Seasonal-percentile heat, IMD rainfall categories, Beaufort wind, standardized pressure anomalies, FIRMS thermal anomalies, Theil–Sen trends.',
  'Threshold and statistical methods with explicit abstention when the reference period is < 10 years. No confidence percentages.', 'experimental',
  array['Perkins & Alexander (2013) J. Climate 26:4500', 'IMD heat-wave and rainfall category definitions', 'Sen (1968) JASA 63:1379']),
('AETHER-SW-001', 'Space weather intelligence (initial)', 'space_weather', 'NOAA G/S/R scales, Gonzalez et al. southward-Bz criteria, solar wind speed conventions, official SWPC alerts.',
  'Official thresholds; impacts are general, not asset-specific.', 'experimental', array['NOAA Space Weather Scales', 'Gonzalez et al. (1994) JGR 99:5771']),
('eo-spectral-indices', 'Sentinel-2 NDVI / NDWI', 'earth_observation', 'Cloud-masked (SCL) NDVI and McFeeters NDWI on regional windows.',
  'NDVI (Rouse 1974); NDWI (McFeeters 1996). Indices alone do not classify floods or damage.', 'experimental', array['McFeeters (1996) IJRS 17:1425'])
on conflict (id) do update set status = excluded.status, methodology = excluded.methodology, description = excluded.description;

insert into public.model_versions (model_id, version, configuration) values
('AETHER-ENV-001', '0.2.0', '{"heat_percentile": 90, "window_days": 7, "min_consecutive_days": 3, "min_reference_years": 10, "pressure_abs_z": 2.5, "beaufort_near_gale_m_s": 13.9}'),
('AETHER-SW-001', '0.2.0', '{"bz_intense_nT": -10, "bz_intense_hours": 3, "bz_moderate_nT": -5, "bz_moderate_hours": 2, "sw_elevated_km_s": 500, "sw_high_km_s": 700}'),
('eo-spectral-indices', '0.2.0', '{"scl_valid_classes": [4,5,6,7,11], "ndwi": "mcfeeters"}')
on conflict (model_id, version) do nothing;

insert into public.data_retention_policies (table_name, retain_days, only_unsaved) values
('environmental_observations', 90, false), ('ingestion_runs', 30, false), ('data_quality_reports', 30, false),
('forecasts', 30, false), ('scientific_datasets', 14, false), ('analysis_jobs', 30, true)
on conflict (table_name) do nothing;
