-- =============================================================================
-- Voyed Aether — Migration 0004: scientific data, models, jobs, risk, reports,
-- alerts, audit and system health
-- =============================================================================

-- ---------------------------------------------------------------- data sources
create table if not exists public.data_sources (
  id                 text primary key,               -- e.g. 'noaa-swpc-kp'
  name               text not null,
  provider           text not null,
  endpoint           text,
  documentation_url  text,
  authentication     text not null default 'none',
  licence            text,
  update_frequency   text,
  data_formats       text[],
  verified_on        date,                           -- date the endpoint/format was last checked by a person
  integration_status public.engine_status not null default 'planned',
  notes              text,
  created_at         timestamptz not null default now()
);

create table if not exists public.scientific_datasets (
  id              uuid primary key default extensions.gen_random_uuid(),
  source_id       text not null references public.data_sources (id),
  name            text not null,
  version         text,
  spatial_extent  extensions.geography(Polygon, 4326),
  temporal_start  timestamptz,
  temporal_end    timestamptz,
  checksum        text,
  storage_path    text,
  retrieved_at    timestamptz not null default now(),
  provenance      jsonb not null default '{}'::jsonb
);

-- Point observations (both terrestrial and space-weather scalar series).
create table if not exists public.environmental_observations (
  id            bigint generated always as identity primary key,
  source_id     text not null references public.data_sources (id),
  dataset_id    uuid references public.scientific_datasets (id) on delete set null,
  parameter     text not null,                        -- e.g. 'kp_index', 'air_temperature_2m'
  value         double precision not null,
  unit          text not null,
  data_class    public.data_class not null,
  observed_at   timestamptz not null,                 -- valid time of the value
  retrieved_at  timestamptz not null default now(),
  location      extensions.geography(Point, 4326),    -- null for global indices
  quality_flag  text,
  provenance    jsonb not null default '{}'::jsonb,
  unique (source_id, parameter, observed_at, data_class)
);
create index if not exists environmental_observations_param_time_idx on public.environmental_observations (parameter, observed_at desc);
create index if not exists environmental_observations_location_gix on public.environmental_observations using gist (location);

create table if not exists public.orbital_observations (
  id               bigint generated always as identity primary key,
  norad_id         integer not null,
  object_name      text,
  source_id        text not null references public.data_sources (id),
  epoch            timestamptz not null,
  element_set      jsonb not null,                    -- OMM keywords as published
  data_class       public.data_class not null default 'observed', -- element sets are fitted to tracking data
  retrieved_at     timestamptz not null default now(),
  unique (norad_id, epoch, source_id)
);
create index if not exists orbital_observations_norad_epoch_idx on public.orbital_observations (norad_id, epoch desc);

create table if not exists public.environmental_events (
  id           uuid primary key default extensions.gen_random_uuid(),
  source_id    text references public.data_sources (id),
  event_type   text not null,                         -- 'geomagnetic_storm', 'flood', 'wildfire', ...
  severity     text,
  starts_at    timestamptz not null,
  ends_at      timestamptz,
  footprint    extensions.geography(MultiPolygon, 4326),
  data_class   public.data_class not null,
  description  text,
  provenance   jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now()
);
create index if not exists environmental_events_time_idx on public.environmental_events (starts_at desc);
create index if not exists environmental_events_footprint_gix on public.environmental_events using gist (footprint);

create table if not exists public.forecasts (
  id             bigint generated always as identity primary key,
  source_id      text not null references public.data_sources (id),
  parameter      text not null,
  issued_at      timestamptz not null,
  valid_at       timestamptz not null,
  value          double precision,
  unit           text,
  probability    double precision check (probability between 0 and 1),
  location       extensions.geography(Point, 4326),
  provenance     jsonb not null default '{}'::jsonb
);
create index if not exists forecasts_param_valid_idx on public.forecasts (parameter, valid_at);

-- ---------------------------------------------------------------- models
create table if not exists public.scientific_models (
  id            text primary key,                     -- e.g. 'kp-noaa-gscale'
  name          text not null,
  engine        text not null,                        -- engines/<package>
  description   text not null,
  methodology   text,
  status        public.engine_status not null default 'planned',
  references_   text[],
  created_at    timestamptz not null default now()
);

create table if not exists public.model_versions (
  id            uuid primary key default extensions.gen_random_uuid(),
  model_id      text not null references public.scientific_models (id) on delete cascade,
  version       text not null,
  git_commit    text,
  configuration jsonb not null default '{}'::jsonb,
  released_at   timestamptz not null default now(),
  unique (model_id, version)
);

create table if not exists public.model_evaluations (
  id                uuid primary key default extensions.gen_random_uuid(),
  model_version_id  uuid not null references public.model_versions (id) on delete cascade,
  dataset_id        uuid references public.scientific_datasets (id),
  metric            text not null,                    -- 'MAE', 'RMSE', 'Brier', 'F1', ...
  value             double precision not null,
  baseline          text,
  baseline_value    double precision,
  evaluated_at      timestamptz not null default now(),
  notes             text
);

-- ---------------------------------------------------------------- analysis jobs
create table if not exists public.analysis_jobs (
  id                uuid primary key default extensions.gen_random_uuid(),
  organisation_id   uuid not null references public.organisations (id) on delete cascade,
  user_id           uuid not null references public.profiles (id),
  job_type          text not null,                    -- e.g. 'orbital.propagate'
  input_parameters  jsonb not null default '{}'::jsonb,
  selected_datasets text[] not null default '{}',
  model_version_id  uuid references public.model_versions (id),
  status            public.job_status not null default 'queued',
  progress          double precision check (progress between 0 and 1),
  queued_at         timestamptz not null default now(),
  started_at        timestamptz,
  finished_at       timestamptz,
  error             jsonb,
  limitations       text[],
  worker_id         text
);
create index if not exists analysis_jobs_org_idx on public.analysis_jobs (organisation_id, queued_at desc);
create index if not exists analysis_jobs_queue_idx on public.analysis_jobs (status, queued_at) where status = 'queued';

create table if not exists public.analysis_results (
  id               uuid primary key default extensions.gen_random_uuid(),
  job_id           uuid not null references public.analysis_jobs (id) on delete cascade,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  result           jsonb not null,
  data_class       public.data_class not null,
  provenance       jsonb not null default '{}'::jsonb,
  created_at       timestamptz not null default now()
);
create index if not exists analysis_results_job_idx on public.analysis_results (job_id);

create table if not exists public.risk_assessments (
  id                uuid primary key default extensions.gen_random_uuid(),
  organisation_id   uuid not null references public.organisations (id) on delete cascade,
  asset_id          uuid not null references public.infrastructure_assets (id) on delete cascade,
  job_id            uuid references public.analysis_jobs (id) on delete set null,
  model_version_id  uuid references public.model_versions (id),
  hazard_type       text not null,
  classification    public.risk_class not null,
  -- score is an ordinal index, NOT a probability; interpretation documented in docs/risk-methodology.md
  score             double precision,
  score_definition  text,
  confidence        text check (confidence in ('low', 'medium', 'high')),
  evidence          jsonb not null default '[]'::jsonb,
  recommended_actions jsonb not null default '[]'::jsonb,
  missing_information text[],
  limitations       text[],
  assessed_at       timestamptz not null default now(),
  check (classification = 'insufficient_information' or score_definition is not null or score is null)
);
create index if not exists risk_assessments_asset_idx on public.risk_assessments (asset_id, assessed_at desc);

create table if not exists public.reports (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  asset_id         uuid references public.infrastructure_assets (id) on delete set null,
  title            text not null,
  report_number    text not null unique default ('VA-' || to_char(now(), 'YYYYMMDD') || '-' || substr(extensions.gen_random_uuid()::text, 1, 8)),
  storage_path     text,                              -- Supabase Storage object in bucket 'reports'
  created_by       uuid references public.profiles (id) on delete set null,
  created_at       timestamptz not null default now()
);
create index if not exists reports_org_idx on public.reports (organisation_id, created_at desc);

create table if not exists public.alerts (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  asset_id         uuid references public.infrastructure_assets (id) on delete cascade,
  severity         public.alert_severity not null,
  title            text not null,
  body             text,
  source           text,
  data_class       public.data_class not null,
  raised_at        timestamptz not null default now(),
  acknowledged_at  timestamptz,
  acknowledged_by  uuid references public.profiles (id) on delete set null
);
create index if not exists alerts_org_idx on public.alerts (organisation_id, raised_at desc);

create table if not exists public.audit_logs (
  id               bigint generated always as identity primary key,
  organisation_id  uuid references public.organisations (id) on delete set null,
  actor_id         uuid references public.profiles (id) on delete set null,
  action           text not null,
  target_table     text,
  target_id        text,
  details          jsonb not null default '{}'::jsonb,
  created_at       timestamptz not null default now()
);
create index if not exists audit_logs_org_idx on public.audit_logs (organisation_id, created_at desc);

create table if not exists public.system_health (
  id           bigint generated always as identity primary key,
  component    text not null,
  status       text not null check (status in ('operational', 'degraded', 'down', 'unknown')),
  detail       jsonb not null default '{}'::jsonb,
  checked_at   timestamptz not null default now()
);
create index if not exists system_health_component_idx on public.system_health (component, checked_at desc);

-- ---------------------------------------------------------------- functions
-- Users cannot UPDATE analysis_jobs directly (that would let them forge
-- results). Cancellation goes through this function.
create or replace function public.cancel_analysis_job(job uuid)
returns public.analysis_jobs
language plpgsql security definer
set search_path = ''
as $$
declare j public.analysis_jobs;
begin
  select * into j from public.analysis_jobs where id = job;
  if j.id is null or not (private.has_org_permission(j.organisation_id, 'analyses.run') or private.is_super_admin()) then
    raise exception 'job not found' using errcode = 'P0002';
  end if;
  if j.status not in ('queued', 'processing') then
    raise exception 'job is already %', j.status using errcode = '22023';
  end if;
  update public.analysis_jobs set status = 'cancelled', finished_at = now() where id = job returning * into j;
  insert into public.audit_logs (organisation_id, actor_id, action, target_table, target_id)
    values (j.organisation_id, (select auth.uid()), 'analysis_job.cancel', 'analysis_jobs', job::text);
  return j;
end;
$$;
revoke all on function public.cancel_analysis_job(uuid) from public, anon;
grant execute on function public.cancel_analysis_job(uuid) to authenticated;

-- Worker queue claim (service role only): atomically take the oldest queued job.
create or replace function public.claim_next_analysis_job(worker text)
returns public.analysis_jobs
language plpgsql security definer
set search_path = ''
as $$
declare j public.analysis_jobs;
begin
  update public.analysis_jobs
     set status = 'processing', started_at = now(), worker_id = worker
   where id = (select id from public.analysis_jobs where status = 'queued'
               order by queued_at for update skip locked limit 1)
  returning * into j;
  return j;
end;
$$;
revoke all on function public.claim_next_analysis_job(text) from public, anon, authenticated;
