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
