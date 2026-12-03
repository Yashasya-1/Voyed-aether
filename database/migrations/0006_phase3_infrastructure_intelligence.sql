-- =============================================================================
-- Voyed Aether — Migration 0006: Phase 3 infrastructure intelligence
-- Idempotent. Extends the Phase 1 registry (0003) without breaking it.
-- =============================================================================

-- ---------------------------------------------------------------- enums
do $$ begin
  create type public.parameter_provenance as enum ('user_provided', 'manufacturer_specification', 'public_source',
    'model_estimate', 'engineering_assumption', 'unknown');
exception when duplicate_object then null; end $$;
do $$ begin
  create type public.threshold_class as enum ('within_limits', 'approaching_limits', 'threshold_exceeded', 'insufficient_information');
exception when duplicate_object then null; end $$;
do $$ begin
  create type public.threshold_source as enum ('manufacturer_specification', 'operator_defined', 'engineering_standard', 'research_assumption');
exception when duplicate_object then null; end $$;

-- ---------------------------------------------------------------- classification
alter table public.asset_categories add column if not exists group_code text check (group_code in ('A','B','C','D','E'));
alter table public.asset_categories add column if not exists group_label text;
alter table public.asset_categories add column if not exists geometry_kinds text[] not null default '{point}';
alter table public.asset_categories add column if not exists exposure_variables text[] not null default '{}';
alter table public.asset_categories add column if not exists spec_schema jsonb not null default '[]'::jsonb;
alter table public.asset_categories add column if not exists schema_kind text not null default 'generic';
alter table public.asset_categories add column if not exists functional boolean not null default false;
alter table public.asset_categories add column if not exists deprecated boolean not null default false;
alter table public.asset_categories add column if not exists maps_to text references public.asset_categories (code);

-- ---------------------------------------------------------------- assets: geometry, identity, status
alter table public.infrastructure_assets add column if not exists geometry extensions.geography(Geometry, 4326);
alter table public.infrastructure_assets add column if not exists geometry_kind text
  check (geometry_kind in ('point', 'line', 'polygon', 'multipolygon', 'bbox', 'orbit'));
alter table public.infrastructure_assets add column if not exists asset_code text check (char_length(asset_code) <= 64);
alter table public.infrastructure_assets add column if not exists operational_status text not null default 'unknown'
  check (operational_status in ('operational', 'under_construction', 'planned', 'standby', 'decommissioned', 'unknown'));
alter table public.infrastructure_assets add column if not exists construction_date date;
alter table public.infrastructure_assets add column if not exists responsible_person text check (char_length(responsible_person) <= 200);
alter table public.infrastructure_assets add column if not exists monitoring_priority smallint not null default 3 check (monitoring_priority between 1 and 4);
alter table public.infrastructure_assets add column if not exists updated_by uuid references public.profiles (id) on delete set null;
create unique index if not exists infrastructure_assets_code_uq on public.infrastructure_assets (organisation_id, asset_code) where asset_code is not null;
create index if not exists infrastructure_assets_geometry_gix on public.infrastructure_assets using gist (geometry);
create index if not exists infrastructure_assets_category_idx on public.infrastructure_assets (organisation_id, category);

-- Keep the Phase 1 `location` (representative point) consistent with the new geometry, and back-fill geometry for
-- Phase 1 rows that only had a point/boundary.
create or replace function private.asset_geometry_sync()
returns trigger language plpgsql set search_path = '' as $$
begin
  if new.geometry is not null then
    if extensions.st_srid(new.geometry::extensions.geometry) <> 4326 then
      raise exception 'asset geometry must be EPSG:4326' using errcode = '22023';
    end if;
    new.location := extensions.st_pointonsurface(new.geometry::extensions.geometry)::extensions.geography;
    if new.geometry_kind is null then
      new.geometry_kind := case extensions.geometrytype(new.geometry::extensions.geometry)
        when 'POINT' then 'point' when 'LINESTRING' then 'line' when 'MULTILINESTRING' then 'line'
        when 'POLYGON' then 'polygon' when 'MULTIPOLYGON' then 'multipolygon' else null end;
    end if;
  elsif new.location is not null then
    new.geometry := new.location;
    new.geometry_kind := coalesce(new.geometry_kind, 'point');
  end if;
  return new;
end; $$;
drop trigger if exists infrastructure_assets_geometry_sync on public.infrastructure_assets;
create trigger infrastructure_assets_geometry_sync before insert or update of geometry, location on public.infrastructure_assets
  for each row execute function private.asset_geometry_sync();
update public.infrastructure_assets set geometry = coalesce(boundary, location) where geometry is null and (location is not null or boundary is not null);

-- ---------------------------------------------------------------- engineering parameters with provenance
create table if not exists public.asset_parameters (
  id                uuid primary key default extensions.gen_random_uuid(),
  asset_id          uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id   uuid not null references public.organisations (id) on delete cascade,
  section           text not null check (section in ('general', 'geographic', 'engineering', 'operational', 'spacecraft')),
  key               text not null check (key ~ '^[a-z0-9_]{1,64}$'),
  value_num         double precision,
  value_text        text check (char_length(value_text) <= 4000),
  value_json        jsonb,
  unit              text,
  provenance        public.parameter_provenance not null,
  source_reference  text check (char_length(source_reference) <= 1000),
  uncertainty       text check (char_length(uncertainty) <= 500),
  recorded_by       uuid references public.profiles (id) on delete set null,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  unique (asset_id, key),
  -- 'unknown' carries no value; any other provenance must carry exactly the kind of value it declares.
  check ((provenance = 'unknown') = (value_num is null and value_text is null and value_json is null)),
  check (provenance not in ('manufacturer_specification', 'public_source', 'model_estimate', 'engineering_assumption')
         or char_length(coalesce(source_reference, '')) > 0)
);
create index if not exists asset_parameters_org_idx on public.asset_parameters (organisation_id);
create or replace trigger asset_parameters_touch before update on public.asset_parameters
  for each row execute function private.touch_updated_at();

-- Child rows must belong to the same organisation as their asset (prevents cross-tenant attachment).
create or replace function private.child_org_matches_asset()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (select 1 from public.infrastructure_assets a where a.id = new.asset_id and a.organisation_id = new.organisation_id) then
    raise exception 'organisation_id must match the asset''s organisation' using errcode = '23514';
  end if;
  return new;
end; $$;

-- ---------------------------------------------------------------- groups
create table if not exists public.asset_groups (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  name             text not null check (char_length(name) between 1 and 120),
  description      text check (char_length(description) <= 2000),
  created_by       uuid references public.profiles (id) on delete set null,
  created_at       timestamptz not null default now(),
  unique (organisation_id, name)
);
create table if not exists public.asset_group_members (
  group_id         uuid not null references public.asset_groups (id) on delete cascade,
  asset_id         uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  added_at         timestamptz not null default now(),
  primary key (group_id, asset_id)
);
create or replace function private.group_member_org_matches()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (select 1 from public.asset_groups g where g.id = new.group_id and g.organisation_id = new.organisation_id)
     or not exists (select 1 from public.infrastructure_assets a where a.id = new.asset_id and a.organisation_id = new.organisation_id) then
    raise exception 'group, asset and membership must belong to the same organisation' using errcode = '23514';
  end if;
  return new;
end; $$;
drop trigger if exists asset_group_members_org on public.asset_group_members;
create trigger asset_group_members_org before insert or update on public.asset_group_members
  for each row execute function private.group_member_org_matches();

-- ---------------------------------------------------------------- spacecraft profiles (extends satellite_profiles)
alter table public.satellite_profiles add column if not exists operator_name text check (char_length(operator_name) <= 200);
alter table public.satellite_profiles add column if not exists mission_type text check (char_length(mission_type) <= 120);
alter table public.satellite_profiles add column if not exists launch_date date;
alter table public.satellite_profiles add column if not exists operational_status text not null default 'unknown'
  check (operational_status in ('operational', 'partially_operational', 'non_operational', 'decayed', 'unknown'));
alter table public.satellite_profiles add column if not exists orbit_class text check (orbit_class in ('LEO', 'MEO', 'GEO', 'HEO'));
alter table public.satellite_profiles add column if not exists catalogue_source text not null default 'manual'
  check (catalogue_source in ('celestrak', 'manual'));
comment on column public.satellite_profiles.mass_kg is 'DEPRECATED (Phase 3): use asset_parameters with provenance.';
comment on column public.satellite_profiles.cross_section_m2 is 'DEPRECATED (Phase 3): use asset_parameters with provenance.';
comment on column public.satellite_profiles.drag_coefficient is 'DEPRECATED (Phase 3): use asset_parameters with provenance.';
create unique index if not exists satellite_profiles_org_norad_uq on public.satellite_profiles (organisation_id, norad_id) where norad_id is not null;

create table if not exists public.orbital_element_sets (
  id                 uuid primary key default extensions.gen_random_uuid(),
  asset_id           uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id    uuid not null references public.organisations (id) on delete cascade,
  norad_id           integer check (norad_id > 0),
  epoch              timestamptz not null,
  omm                jsonb not null,
  source             text not null check (source in ('celestrak', 'user_supplied')),
  retrieved_at       timestamptz not null default now(),
  inclination_deg    double precision,
  eccentricity       double precision,
  period_min         double precision,
  perigee_km         double precision,
  apogee_km          double precision,
  unique (asset_id, epoch)
);
create index if not exists orbital_element_sets_asset_idx on public.orbital_element_sets (asset_id, epoch desc);

-- ---------------------------------------------------------------- exposure records (asset analysis history)
create table if not exists public.exposure_records (
  id               uuid primary key default extensions.gen_random_uuid(),
  asset_id         uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  engine           text not null,
  engine_version   text not null,
  mode             text not null check (mode in ('current_forecast', 'historical', 'orbital', 'monitoring')),
  period_start     timestamptz,
  period_end       timestamptz,
  summary          jsonb not null default '{}'::jsonb,
  result           jsonb not null,
  sources          text[] not null default '{}',
  overall_class    public.threshold_class,
  created_by       uuid references public.profiles (id) on delete set null,
  created_at       timestamptz not null default now()
);
create index if not exists exposure_records_asset_idx on public.exposure_records (asset_id, created_at desc);
create index if not exists exposure_records_org_idx on public.exposure_records (organisation_id, created_at desc);

-- ---------------------------------------------------------------- operational thresholds
create table if not exists public.operational_thresholds (
  id                    uuid primary key default extensions.gen_random_uuid(),
  asset_id              uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id       uuid not null references public.organisations (id) on delete cascade,
  name                  text not null check (char_length(name) between 1 and 120),
  variable              text not null,
  operator              text not null check (operator in ('above', 'below')),
  limit_value           double precision not null,
  unit                  text not null,
  approach_margin       double precision check (approach_margin >= 0),
  min_duration_minutes  double precision not null default 0 check (min_duration_minutes >= 0 and min_duration_minutes <= 10080),
  condition_group       text check (char_length(condition_group) <= 60),
  applies_to            text not null default 'both' check (applies_to in ('observed', 'forecast', 'both')),
  source_type           public.threshold_source not null,
  source_reference      text not null check (char_length(source_reference) between 1 and 1000),
  enabled               boolean not null default true,
  created_by            uuid references public.profiles (id) on delete set null,
  created_at            timestamptz not null default now(),
  updated_at            timestamptz not null default now()
);
create index if not exists operational_thresholds_asset_idx on public.operational_thresholds (asset_id);
create or replace trigger operational_thresholds_touch before update on public.operational_thresholds
  for each row execute function private.touch_updated_at();

-- ---------------------------------------------------------------- vulnerability parameters (framework)
create table if not exists public.vulnerability_parameters (
  id                    uuid primary key default extensions.gen_random_uuid(),
  asset_id              uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id       uuid not null references public.organisations (id) on delete cascade,
  hazard_type           text not null,
  exposure_variable     text not null,
  parameter             text,
  value                 double precision,
  unit                  text,
  fragility             jsonb,
  validated             boolean not null default false,
  threshold_id          uuid references public.operational_thresholds (id) on delete set null,
  consequence_category  text not null check (consequence_category in ('service_interruption', 'reduced_output', 'physical_damage',
                                                                    'safety', 'environmental', 'financial', 'unknown')),
  uncertainty           text,
  provenance            public.parameter_provenance not null,
  references_text       text,
  created_by            uuid references public.profiles (id) on delete set null,
  created_at            timestamptz not null default now(),
  check (not validated or char_length(coalesce(references_text, '')) > 0)
);
create index if not exists vulnerability_parameters_asset_idx on public.vulnerability_parameters (asset_id);

-- ---------------------------------------------------------------- monitoring
create table if not exists public.monitoring_configurations (
  id                   uuid primary key default extensions.gen_random_uuid(),
  asset_id             uuid not null unique references public.infrastructure_assets (id) on delete cascade,
  organisation_id      uuid not null references public.organisations (id) on delete cascade,
  variables            text[] not null default '{}',
  interval_minutes     integer not null default 360 check (interval_minutes between 60 and 10080),
  sources              text[] not null default '{}',
  alert_preferences    jsonb not null default '{"min_class": "threshold_exceeded", "cooldown_minutes": 360}'::jsonb,
  priority             smallint not null default 3 check (priority between 1 and 4),
  status               text not null default 'active' check (status in ('active', 'paused', 'error')),
  last_evaluated_at    timestamptz,
  last_success_at      timestamptz,
  next_due_at          timestamptz,
  last_error           text,
  created_by           uuid references public.profiles (id) on delete set null,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now()
);
create index if not exists monitoring_configurations_due_idx on public.monitoring_configurations (status, next_due_at);
create or replace trigger monitoring_configurations_touch before update on public.monitoring_configurations
  for each row execute function private.touch_updated_at();

create table if not exists public.monitoring_executions (
  id                 uuid primary key default extensions.gen_random_uuid(),
  configuration_id   uuid references public.monitoring_configurations (id) on delete set null,
  asset_id           uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id    uuid not null references public.organisations (id) on delete cascade,
  trigger            text not null check (trigger in ('manual', 'scheduled', 'on_demand')),
  status             text not null check (status in ('running', 'completed', 'failed')),
  started_at         timestamptz not null default now(),
  finished_at        timestamptz,
  overall_class      public.threshold_class,
  exceedance_count   integer not null default 0,
  alerts_created     integer not null default 0,
  summary            jsonb not null default '{}'::jsonb,
  error              text,
  requested_by       uuid references public.profiles (id) on delete set null
);
create index if not exists monitoring_executions_asset_idx on public.monitoring_executions (asset_id, started_at desc);

create table if not exists public.threshold_exceedance_events (
  id                     uuid primary key default extensions.gen_random_uuid(),
  threshold_id           uuid references public.operational_thresholds (id) on delete set null,
  asset_id               uuid not null references public.infrastructure_assets (id) on delete cascade,
  organisation_id        uuid not null references public.organisations (id) on delete cascade,
  execution_id           uuid references public.monitoring_executions (id) on delete set null,
  classification         public.threshold_class not null,
  data_part              text not null check (data_part in ('observed', 'forecast')),
  worst_value            double precision,
  limit_value            double precision,
  unit                   text,
  first_exceedance       timestamptz,
  duration_minutes       double precision,
  lead_time_hours        double precision,
  details                jsonb not null default '{}'::jsonb,
  created_at             timestamptz not null default now()
);
create index if not exists threshold_exceedance_events_asset_idx on public.threshold_exceedance_events (asset_id, created_at desc);

-- ---------------------------------------------------------------- alerts: link, deduplication, cooldown
alter table public.alerts add column if not exists threshold_id uuid references public.operational_thresholds (id) on delete set null;
alter table public.alerts add column if not exists execution_id uuid references public.monitoring_executions (id) on delete set null;
alter table public.alerts add column if not exists dedup_key text;
alter table public.alerts add column if not exists classification public.threshold_class;
alter table public.alerts add column if not exists occurrences integer not null default 1;
alter table public.alerts add column if not exists last_seen_at timestamptz;
alter table public.alerts add column if not exists details jsonb not null default '{}'::jsonb;
-- At most one OPEN alert per dedup key per organisation; repeats increment `occurrences` instead.
create unique index if not exists alerts_open_dedup_uq on public.alerts (organisation_id, dedup_key)
  where dedup_key is not null and acknowledged_at is null;

-- ---------------------------------------------------------------- asset audit log (readable by asset readers)
create table if not exists public.asset_audit_log (
  id               bigint generated always as identity primary key,
  asset_id         uuid not null,
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  actor_id         uuid references public.profiles (id) on delete set null,
  action           text not null check (action in ('insert', 'update', 'delete')),
  table_name       text not null,
  record_id        text not null,
  changes          jsonb not null default '{}'::jsonb,
  created_at       timestamptz not null default now()
);
create index if not exists asset_audit_log_asset_idx on public.asset_audit_log (asset_id, created_at desc);

create or replace function private.audit_asset_change()
returns trigger language plpgsql security definer set search_path = '' as $$
declare
  rec jsonb := case when tg_op = 'DELETE' then to_jsonb(old) else to_jsonb(new) end;
  prev jsonb := case when tg_op = 'UPDATE' then to_jsonb(old) else null end;
  diff jsonb := '{}'::jsonb;
  k text;
  aid uuid := case when tg_table_name = 'infrastructure_assets' then (rec->>'id')::uuid else (rec->>'asset_id')::uuid end;
begin
  if tg_op = 'UPDATE' then
    for k in select jsonb_object_keys(rec) loop
      if k not in ('updated_at', 'geometry', 'location', 'boundary') and (rec->k) is distinct from (prev->k) then
        diff := diff || jsonb_build_object(k, jsonb_build_object('from', prev->k, 'to', rec->k));
      end if;
    end loop;
    if (rec->'geometry') is distinct from (prev->'geometry') then diff := diff || '{"geometry": "changed"}'::jsonb; end if;
    if diff = '{}'::jsonb then return null; end if;
  else
    diff := rec - 'geometry' - 'location' - 'boundary';
  end if;
  insert into public.asset_audit_log (asset_id, organisation_id, actor_id, action, table_name, record_id, changes)
  values (aid, (rec->>'organisation_id')::uuid, auth.uid(), lower(tg_op), tg_table_name, coalesce(rec->>'id', rec->>'asset_id'), diff);
  return null;
end; $$;

do $$
declare t text;
begin
  foreach t in array array['infrastructure_assets', 'asset_parameters', 'operational_thresholds', 'monitoring_configurations',
                           'satellite_profiles', 'vulnerability_parameters'] loop
    execute format('drop trigger if exists %1$s_audit on public.%1$I', t);
    execute format('create trigger %1$s_audit after insert or update or delete on public.%1$I for each row execute function private.audit_asset_change()', t);
  end loop;
  foreach t in array array['asset_parameters', 'orbital_element_sets', 'exposure_records', 'operational_thresholds',
                           'vulnerability_parameters', 'monitoring_configurations', 'monitoring_executions', 'threshold_exceedance_events'] loop
    execute format('drop trigger if exists %1$s_org_check on public.%1$I', t);
    execute format('create trigger %1$s_org_check before insert or update on public.%1$I for each row execute function private.child_org_matches_asset()', t);
  end loop;
end $$;

-- ---------------------------------------------------------------- read views (security_invoker → RLS applies)
create or replace view public.infrastructure_assets_v3
with (security_invoker = true) as
select a.id, a.organisation_id, a.name, a.asset_code, a.category, c.label as category_label, c.group_code, c.domain,
       a.status, a.operational_status, a.criticality, a.monitoring_priority, a.construction_date, a.responsible_person,
       a.description, a.elevation_m, a.geometry_kind, a.created_at, a.updated_at, a.archived_at,
       extensions.st_y(a.location::extensions.geometry) as latitude,
       extensions.st_x(a.location::extensions.geometry) as longitude,
       extensions.st_asgeojson(a.geometry::extensions.geometry, 7)::jsonb as geometry_geojson
from public.infrastructure_assets a
join public.asset_categories c on c.code = a.category;

-- Bounded bbox query (RLS applies via security invoker): assets whose geometry intersects a lon/lat box ≤ 400 deg².
create or replace function public.assets_in_bbox(west double precision, south double precision, east double precision, north double precision)
returns setof public.infrastructure_assets_v3
language plpgsql stable security invoker set search_path = '' as $$
begin
  if west >= east or south >= north or (east - west) * (north - south) > 400 then
    raise exception 'bounding box must be ordered and at most 400 square degrees' using errcode = '22023';
  end if;
  return query select v.* from public.infrastructure_assets_v3 v
    join public.infrastructure_assets a on a.id = v.id
    where a.geometry is not null
      and extensions.st_intersects(a.geometry::extensions.geometry, extensions.st_makeenvelope(west, south, east, north, 4326));
end; $$;

-- ---------------------------------------------------------------- retention (extends 0005)
alter table public.data_retention_policies drop constraint if exists data_retention_policies_table_name_check;
alter table public.data_retention_policies add constraint data_retention_policies_table_name_check check (table_name in (
  'environmental_observations', 'ingestion_runs', 'data_quality_reports', 'forecasts', 'scientific_datasets', 'analysis_jobs',
  'monitoring_executions', 'threshold_exceedance_events', 'exposure_records')) not valid;  -- not valid: later migrations extend the list; re-applying must not fail on their rows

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
    end if;
    get diagnostics n = row_count;
    out := out || jsonb_build_object(p.table_name, n);
  end loop;
  return out;
end;
$$;
revoke execute on function public.apply_retention() from public, anon, authenticated;

insert into public.data_retention_policies (table_name, retain_days) values
  ('monitoring_executions', 90), ('threshold_exceedance_events', 365), ('exposure_records', 60)
on conflict (table_name) do nothing;

-- ---------------------------------------------------------------- transactional registration (SECURITY INVOKER: caller's RLS applies)
-- One call creates the asset and its parameters, optional spacecraft profile + element set, thresholds and monitoring
-- configuration atomically. Validation of values happens in the API (AETHER classification) and again by constraints here.
create or replace function public.register_asset(asset jsonb, parameters jsonb default '[]'::jsonb, spacecraft jsonb default null,
                                                 element_set jsonb default null, thresholds jsonb default '[]'::jsonb,
                                                 monitoring jsonb default null)
returns uuid
language plpgsql security invoker set search_path = ''
as $$
declare
  aid uuid;
  org uuid := (asset->>'organisation_id')::uuid;
  uid uuid := auth.uid();
  p jsonb;
begin
  if jsonb_array_length(coalesce(parameters, '[]')) > 200 or jsonb_array_length(coalesce(thresholds, '[]')) > 50 then
    raise exception 'too many parameters or thresholds in one registration' using errcode = '22023';
  end if;
  insert into public.infrastructure_assets (organisation_id, name, category, geometry, geometry_kind, asset_code, description,
      operational_status, construction_date, criticality, monitoring_priority, responsible_person, elevation_m, created_by, updated_by)
  values (org, asset->>'name', asset->>'category',
      case when asset->>'geometry_ewkt' is null then null else (asset->>'geometry_ewkt')::extensions.geography end,
      asset->>'geometry_kind', nullif(asset->>'asset_code', ''), asset->>'description',
      coalesce(asset->>'operational_status', 'unknown'), (asset->>'construction_date')::date, (asset->>'criticality')::smallint,
      coalesce((asset->>'monitoring_priority')::smallint, 3), asset->>'responsible_person', (asset->>'elevation_m')::double precision, uid, uid)
  returning id into aid;

  for p in select * from jsonb_array_elements(coalesce(parameters, '[]')) loop
    insert into public.asset_parameters (asset_id, organisation_id, section, key, value_num, value_text, value_json, unit, provenance,
                                         source_reference, uncertainty, recorded_by)
    values (aid, org, p->>'section', p->>'key', (p->>'value_num')::double precision, p->>'value_text',
            case when p->'value_json' is null or jsonb_typeof(p->'value_json') = 'null' then null else p->'value_json' end,
            p->>'unit', (p->>'provenance')::public.parameter_provenance, p->>'source_reference', p->>'uncertainty', uid);
  end loop;

  if spacecraft is not null then
    insert into public.satellite_profiles (asset_id, organisation_id, norad_id, international_designator, operator_name, mission_type,
                                           launch_date, operational_status, orbit_class, catalogue_source)
    values (aid, org, (spacecraft->>'norad_id')::integer, spacecraft->>'international_designator', spacecraft->>'operator_name',
            spacecraft->>'mission_type', (spacecraft->>'launch_date')::date, coalesce(spacecraft->>'operational_status', 'unknown'),
            spacecraft->>'orbit_class', coalesce(spacecraft->>'catalogue_source', 'manual'));
  end if;
  if element_set is not null then
    insert into public.orbital_element_sets (asset_id, organisation_id, norad_id, epoch, omm, source, inclination_deg, eccentricity,
                                             period_min, perigee_km, apogee_km)
    values (aid, org, (element_set->>'norad_id')::integer, (element_set->>'epoch')::timestamptz, element_set->'omm', element_set->>'source',
            (element_set->>'inclination_deg')::double precision, (element_set->>'eccentricity')::double precision,
            (element_set->>'period_min')::double precision, (element_set->>'perigee_km')::double precision, (element_set->>'apogee_km')::double precision);
  end if;
  for p in select * from jsonb_array_elements(coalesce(thresholds, '[]')) loop
    insert into public.operational_thresholds (asset_id, organisation_id, name, variable, operator, limit_value, unit, approach_margin,
        min_duration_minutes, condition_group, applies_to, source_type, source_reference, created_by)
    values (aid, org, p->>'name', p->>'variable', p->>'operator', (p->>'limit_value')::double precision, p->>'unit',
            (p->>'approach_margin')::double precision, coalesce((p->>'min_duration_minutes')::double precision, 0), p->>'condition_group',
            coalesce(p->>'applies_to', 'both'), (p->>'source_type')::public.threshold_source, p->>'source_reference', uid);
  end loop;
  if monitoring is not null then
    insert into public.monitoring_configurations (asset_id, organisation_id, variables, interval_minutes, sources, alert_preferences,
                                                  priority, status, created_by, next_due_at)
    values (aid, org, array(select jsonb_array_elements_text(coalesce(monitoring->'variables', '[]'))),
            coalesce((monitoring->>'interval_minutes')::integer, 360), array(select jsonb_array_elements_text(coalesce(monitoring->'sources', '[]'))),
            coalesce(monitoring->'alert_preferences', '{"min_class": "threshold_exceeded", "cooldown_minutes": 360}'::jsonb),
            coalesce((monitoring->>'priority')::smallint, 3), coalesce(monitoring->>'status', 'active'), uid, now());
  end if;
  return aid;
end;
$$;
