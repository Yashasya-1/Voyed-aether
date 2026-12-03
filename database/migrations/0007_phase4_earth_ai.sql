-- =============================================================================
-- Voyed Aether — Migration 0007: Phase 4 Earth AI (models, datasets, experiments, hazards, forecasts, exposure)
-- Idempotent. Extends the Phase 1 model tables (0004) instead of duplicating them.
-- Global research catalogue (models, datasets, experiments, evaluations, validation reports): readable by
-- every signed-in user, written only by the service role. Organisation results (hazard events, forecasts,
-- predictions, exposure, saved configurations): organisation-isolated by RLS (policies 0130).
-- =============================================================================

do $$ begin
  create type public.model_status as enum ('experimental', 'trained', 'software_tested', 'scientifically_evaluated',
    'validated_within_scope', 'deprecated', 'blocked');
exception when duplicate_object then null; end $$;

-- ---------------------------------------------------------------- models (extends 0004)
alter table public.scientific_models add column if not exists objective text;
alter table public.scientific_models add column if not exists algorithm text;
alter table public.scientific_models add column if not exists phase smallint;

alter table public.model_versions add column if not exists status public.model_status not null default 'experimental';
alter table public.model_versions add column if not exists training_dataset_version text;
alter table public.model_versions add column if not exists feature_definitions jsonb not null default '{}'::jsonb;
alter table public.model_versions add column if not exists hyperparameters jsonb not null default '{}'::jsonb;
alter table public.model_versions add column if not exists training_date date;
alter table public.model_versions add column if not exists validation_metrics jsonb not null default '{}'::jsonb;
alter table public.model_versions add column if not exists geographic_validation_scope text not null default 'not validated';
alter table public.model_versions add column if not exists temporal_validation_scope text not null default 'not validated';
alter table public.model_versions add column if not exists computational_requirements text;
alter table public.model_versions add column if not exists known_limitations text[] not null default '{}';
alter table public.model_versions add column if not exists evidence text[] not null default '{}';
alter table public.model_versions add column if not exists updated_at timestamptz not null default now();
alter table public.model_versions drop constraint if exists model_versions_validated_scope;
alter table public.model_versions add constraint model_versions_validated_scope check (
  status <> 'validated_within_scope' or (geographic_validation_scope <> 'not validated' and validation_metrics <> '{}'::jsonb));

create table if not exists public.model_artefacts (
  id                uuid primary key default extensions.gen_random_uuid(),
  model_version_id  uuid not null unique references public.model_versions (id) on delete cascade,
  path              text not null check (char_length(path) <= 400),
  format            text not null check (format in ('json', 'skops')),          -- pickle/joblib are never accepted
  sha256            text not null check (sha256 ~ '^[0-9a-f]{64}$'),
  bytes             bigint not null check (bytes > 0),
  created_at        timestamptz not null default now()
);

-- ---------------------------------------------------------------- datasets
create table if not exists public.training_datasets (
  id              text primary key check (id ~ '^[a-z0-9][a-z0-9-]{1,80}$'),
  name            text not null,
  source          text not null,
  licence         text not null,
  citation        text,
  commercial_use  text,
  real_data       boolean not null,
  created_at      timestamptz not null default now()
);
create table if not exists public.dataset_versions (
  id                uuid primary key default extensions.gen_random_uuid(),
  dataset_id        text not null references public.training_datasets (id) on delete cascade,
  version           text not null check (version ~ '^[0-9a-f]{16}$'),
  manifest          jsonb not null,
  n_files           integer not null check (n_files >= 0),
  total_bytes       bigint not null check (total_bytes >= 0),
  spatial_extent    extensions.geography(Polygon, 4326),
  temporal_start    date,
  temporal_end      date,
  label_definition  text,
  quality_notes     text[] not null default '{}',
  split             jsonb not null default '{}'::jsonb,
  card              text,
  created_at        timestamptz not null default now(),
  unique (dataset_id, version),
  check (temporal_end is null or temporal_start is null or temporal_end >= temporal_start)
);
create index if not exists dataset_versions_extent_gix on public.dataset_versions using gist (spatial_extent);

-- ---------------------------------------------------------------- experiments, evaluations, validation reports
create table if not exists public.scientific_experiments (
  id                 uuid primary key default extensions.gen_random_uuid(),
  name               text not null,
  engine             text not null,
  status             text not null check (status in ('completed', 'failed', 'blocked')),
  real_data          boolean not null,
  seed               integer,
  config             jsonb not null default '{}'::jsonb,
  dataset_version_ids uuid[] not null default '{}',
  hardware           jsonb not null default '{}'::jsonb,
  resources          jsonb not null default '{}'::jsonb,
  summary            jsonb not null default '{}'::jsonb,
  run_path           text,
  started_at         timestamptz not null,
  finished_at        timestamptz,
  created_at         timestamptz not null default now()
);
create index if not exists scientific_experiments_engine_idx on public.scientific_experiments (engine, started_at desc);

alter table public.model_evaluations add column if not exists experiment_id uuid references public.scientific_experiments (id) on delete set null;
alter table public.model_evaluations add column if not exists dataset_version_id uuid references public.dataset_versions (id) on delete set null;
alter table public.model_evaluations add column if not exists split text check (split in ('train', 'validation', 'test', 'within_scene_block', 'all'));
alter table public.model_evaluations add column if not exists lead_time text;
alter table public.model_evaluations add column if not exists geographic_scope text;
alter table public.model_evaluations add column if not exists temporal_scope text;
alter table public.model_evaluations add column if not exists real_data boolean not null default true;
alter table public.model_evaluations add column if not exists n_samples bigint;
alter table public.model_evaluations add column if not exists interval_95 double precision[];
create index if not exists model_evaluations_version_idx on public.model_evaluations (model_version_id, evaluated_at desc);

create table if not exists public.validation_reports (
  id            uuid primary key default extensions.gen_random_uuid(),
  title         text not null,
  engine        text not null,
  scope         text not null,
  verdict       text check (verdict in ('A', 'B', 'C', 'D')),
  body          text not null,
  evidence      jsonb not null default '[]'::jsonb,
  created_at    timestamptz not null default now()
);

-- ---------------------------------------------------------------- analysis jobs (extends 0004/0005)
alter table public.analysis_jobs add column if not exists model_id text;
alter table public.analysis_jobs add column if not exists model_version text;
alter table public.analysis_jobs add column if not exists progress_message text check (char_length(progress_message) <= 300);

-- ---------------------------------------------------------------- organisation-scoped results
create table if not exists public.hazard_events (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  job_id           uuid references public.analysis_jobs (id) on delete set null,
  hazard_type      text not null check (hazard_type in ('flood', 'surface_water', 'flood_susceptibility', 'extreme_rainfall', 'convective_environment',
                                                        'extreme_heat', 'wildfire', 'fire_weather', 'drought', 'tropical_cyclone', 'environmental_change')),
  hazard_kind      text not null check (hazard_kind in ('observed', 'static_susceptibility', 'forecast', 'simulation', 'historical')),
  engine           text not null,
  model_id         text,
  model_version    text,
  observed_at      timestamptz,
  issued_at        timestamptz,
  valid_from       timestamptz,
  valid_to         timestamptz,
  summary          jsonb not null default '{}'::jsonb,
  provenance       jsonb not null default '{}'::jsonb,
  limitations      text[] not null default '{}',
  created_at       timestamptz not null default now(),
  check (valid_to is null or valid_from is null or valid_to >= valid_from),
  check (hazard_kind <> 'forecast' or issued_at is not null)
);
create index if not exists hazard_events_org_idx on public.hazard_events (organisation_id, created_at desc);
create index if not exists hazard_events_type_idx on public.hazard_events (hazard_type, observed_at desc);

create table if not exists public.hazard_geometries (
  id               uuid primary key default extensions.gen_random_uuid(),
  event_id         uuid not null references public.hazard_events (id) on delete cascade,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  class            text not null,
  geom             extensions.geometry(Geometry, 4326) not null,
  area_km2         double precision check (area_km2 >= 0),
  properties       jsonb not null default '{}'::jsonb
);
create index if not exists hazard_geometries_gix on public.hazard_geometries using gist (geom);
create index if not exists hazard_geometries_event_idx on public.hazard_geometries (event_id);

create or replace function private.child_org_matches_event()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (select 1 from public.hazard_events e where e.id = new.event_id and e.organisation_id = new.organisation_id) then
    raise exception 'organisation_id must match the hazard event''s organisation' using errcode = '23514';
  end if;
  return new;
end; $$;
drop trigger if exists hazard_geometries_org_check on public.hazard_geometries;
create trigger hazard_geometries_org_check before insert or update on public.hazard_geometries for each row execute function private.child_org_matches_event();

create table if not exists public.forecast_records (
  id                  uuid primary key default extensions.gen_random_uuid(),
  organisation_id     uuid not null references public.organisations (id) on delete cascade,
  job_id              uuid references public.analysis_jobs (id) on delete set null,
  asset_id            uuid references public.infrastructure_assets (id) on delete cascade,
  issue_time          timestamptz not null,
  valid_time          timestamptz not null,
  lead_time_hours     double precision generated always as (extract(epoch from (valid_time - issue_time)) / 3600.0) stored,
  variable            text not null,
  unit                text not null,
  model_id            text not null,
  model_version       text not null,
  coverage            extensions.geometry(Geometry, 4326),
  value               double precision,
  status              text not null default 'issued' check (status in ('issued', 'abstained')),
  abstention_reasons  text[] not null default '{}',
  input_sources       jsonb not null default '[]'::jsonb,
  limitations         text[] not null default '{}',
  created_at          timestamptz not null default now(),
  check (valid_time >= issue_time),
  check (status <> 'abstained' or (value is null and cardinality(abstention_reasons) > 0))
);
create index if not exists forecast_records_org_idx on public.forecast_records (organisation_id, valid_time desc);
create index if not exists forecast_records_asset_idx on public.forecast_records (asset_id, valid_time desc);
create index if not exists forecast_records_cov_gix on public.forecast_records using gist (coverage);

create table if not exists public.forecast_uncertainty (
  forecast_id      uuid primary key references public.forecast_records (id) on delete cascade,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  type             text not null check (type in ('none', 'ensemble_quantiles', 'prediction_interval', 'calibrated_probability',
                                                 'uncalibrated_ensemble_frequency', 'sensitivity_range')),
  quantiles        jsonb,
  interval_lower   double precision,
  interval_upper   double precision,
  probability      double precision check (probability between 0 and 1),
  calibration_id   text,
  note             text,
  check (type <> 'calibrated_probability' or (calibration_id is not null and probability is not null)),
  check (probability is null or type in ('calibrated_probability', 'uncalibrated_ensemble_frequency')),
  check (interval_lower is null or interval_upper is null or interval_upper >= interval_lower)
);

create table if not exists public.environmental_predictions (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  job_id           uuid references public.analysis_jobs (id) on delete cascade,
  engine           text not null,
  model_id         text,
  model_version    text,
  prediction_type  text not null,
  valid_time       timestamptz,
  summary          jsonb not null default '{}'::jsonb,
  files            jsonb not null default '[]'::jsonb,
  created_at       timestamptz not null default now()
);
create index if not exists environmental_predictions_org_idx on public.environmental_predictions (organisation_id, created_at desc);

create table if not exists public.infrastructure_exposure_predictions (
  id                         uuid primary key default extensions.gen_random_uuid(),
  organisation_id            uuid not null references public.organisations (id) on delete cascade,
  asset_id                   uuid not null references public.infrastructure_assets (id) on delete cascade,
  job_id                     uuid references public.analysis_jobs (id) on delete set null,
  hazard_event_id            uuid references public.hazard_events (id) on delete set null,
  forecast_record_id         uuid references public.forecast_records (id) on delete set null,
  hazard_type                text not null,
  exposure_status            text not null check (exposure_status in ('intersects', 'within_radius', 'not_exposed', 'no_hazard_geometry',
                                                     'threshold_exceeded', 'approaching_limits', 'within_limits', 'insufficient_information')),
  overlap                    jsonb not null default '{}'::jsonb,
  distance_m                 double precision check (distance_m >= 0),
  potential_arrival_time     timestamptz,
  exposure_duration_minutes  double precision check (exposure_duration_minutes >= 0),
  uncertainty                jsonb not null default '{"type": "none"}'::jsonb,
  evidence                   jsonb not null default '{}'::jsonb,
  created_at                 timestamptz not null default now()
);
create index if not exists exposure_predictions_asset_idx on public.infrastructure_exposure_predictions (asset_id, created_at desc);
create index if not exists exposure_predictions_org_idx on public.infrastructure_exposure_predictions (organisation_id, created_at desc);
drop trigger if exists infrastructure_exposure_predictions_org_check on public.infrastructure_exposure_predictions;
create trigger infrastructure_exposure_predictions_org_check before insert or update on public.infrastructure_exposure_predictions
  for each row execute function private.child_org_matches_asset();

create or replace function private.forecast_asset_org_check()
returns trigger language plpgsql set search_path = '' as $$
begin
  if new.asset_id is not null and not exists (select 1 from public.infrastructure_assets a where a.id = new.asset_id and a.organisation_id = new.organisation_id) then
    raise exception 'organisation_id must match the asset''s organisation' using errcode = '23514';
  end if;
  return new;
end; $$;
drop trigger if exists forecast_records_org_check on public.forecast_records;
create trigger forecast_records_org_check before insert or update on public.forecast_records for each row execute function private.forecast_asset_org_check();

create or replace function private.forecast_uncertainty_org_check()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (select 1 from public.forecast_records f where f.id = new.forecast_id and f.organisation_id = new.organisation_id) then
    raise exception 'organisation_id must match the forecast''s organisation' using errcode = '23514';
  end if;
  return new;
end; $$;
drop trigger if exists forecast_uncertainty_org_check on public.forecast_uncertainty;
create trigger forecast_uncertainty_org_check before insert or update on public.forecast_uncertainty for each row execute function private.forecast_uncertainty_org_check();

create table if not exists public.analysis_configurations (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  name             text not null check (char_length(name) between 1 and 120),
  engine           text not null check (char_length(engine) <= 40),
  config           jsonb not null check (pg_column_size(config) <= 65536),
  created_by       uuid not null default auth.uid() references public.profiles (id) on delete cascade,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (organisation_id, name)
);

-- ---------------------------------------------------------------- audit (writes to the Phase 1 audit_logs table)
create or replace function private.audit_phase4()
returns trigger language plpgsql security definer set search_path = '' as $$
declare r record;
begin
  r := coalesce(new, old);
  insert into public.audit_logs (organisation_id, actor_id, action, target_table, target_id, details)
  values (r.organisation_id, (select auth.uid()), tg_table_name || '.' || lower(tg_op), tg_table_name, r.id::text,
          jsonb_build_object('engine', to_jsonb(r) ->> 'engine', 'name', to_jsonb(r) ->> 'name'));
  return coalesce(new, old);
end; $$;
do $$
declare t text;
begin
  foreach t in array array['hazard_events', 'analysis_configurations'] loop
    execute format('drop trigger if exists %1$s_audit on public.%1$I', t);
    execute format('create trigger %1$s_audit after insert or update or delete on public.%1$I for each row execute function private.audit_phase4()', t);
  end loop;
end $$;

-- ---------------------------------------------------------------- hazards intersecting an asset (security invoker → RLS applies)
create or replace function public.hazards_for_asset(asset uuid, since timestamptz default now() - interval '30 days')
returns table (event_id uuid, hazard_type text, hazard_kind text, class text, observed_at timestamptz, valid_from timestamptz,
               distance_m double precision, intersects boolean)
language sql stable security invoker set search_path = '' as $$
  select e.id, e.hazard_type, e.hazard_kind, g.class, e.observed_at, e.valid_from,
         extensions.st_distance(a.geometry, g.geom::extensions.geography),
         extensions.st_intersects(a.geometry::extensions.geometry, g.geom)
  from public.infrastructure_assets a
  join public.hazard_events e on e.organisation_id = a.organisation_id and e.created_at >= since
  join public.hazard_geometries g on g.event_id = e.id
  where a.id = asset and a.geometry is not null
    and extensions.st_dwithin(a.geometry, g.geom::extensions.geography, 50000)
  order by 7 asc
  limit 200;
$$;

-- ---------------------------------------------------------------- retention (extends 0006)
alter table public.data_retention_policies drop constraint if exists data_retention_policies_table_name_check;
alter table public.data_retention_policies add constraint data_retention_policies_table_name_check check (table_name in (
  'environmental_observations', 'ingestion_runs', 'data_quality_reports', 'forecasts', 'scientific_datasets', 'analysis_jobs',
  'monitoring_executions', 'threshold_exceedance_events', 'exposure_records',
  'hazard_events', 'forecast_records', 'environmental_predictions', 'infrastructure_exposure_predictions'));

create or replace function public.apply_retention()
returns jsonb
language plpgsql security definer
set search_path = ''
as $$
declare p record; n bigint; out jsonb := '{}'::jsonb;
begin
  for p in select * from public.data_retention_policies loop
    n := 0;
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
    elsif p.table_name = 'monitoring_executions' then
      delete from public.monitoring_executions where started_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'threshold_exceedance_events' then
      delete from public.threshold_exceedance_events where created_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'exposure_records' then
      delete from public.exposure_records where created_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'hazard_events' then
      delete from public.hazard_events where created_at < now() - make_interval(days => p.retain_days)
        and (job_id is null or job_id not in (select id from public.analysis_jobs where saved));
    elsif p.table_name = 'forecast_records' then
      delete from public.forecast_records where created_at < now() - make_interval(days => p.retain_days);
    elsif p.table_name = 'environmental_predictions' then
      delete from public.environmental_predictions where created_at < now() - make_interval(days => p.retain_days)
        and (job_id is null or job_id not in (select id from public.analysis_jobs where saved));
    elsif p.table_name = 'infrastructure_exposure_predictions' then
      delete from public.infrastructure_exposure_predictions where created_at < now() - make_interval(days => p.retain_days);
    end if;
    get diagnostics n = row_count;
    out := out || jsonb_build_object(p.table_name, n);
  end loop;
  return out;
end;
$$;
revoke execute on function public.apply_retention() from public, anon, authenticated;

insert into public.data_retention_policies (table_name, retain_days) values
  ('hazard_events', 180), ('forecast_records', 30), ('environmental_predictions', 90), ('infrastructure_exposure_predictions', 90)
on conflict (table_name) do nothing;
