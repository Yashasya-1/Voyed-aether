-- =============================================================================
-- Voyed Aether — Migration 0003: infrastructure asset registry
-- =============================================================================

create table if not exists public.asset_categories (
  code    text primary key,
  label   text not null,
  domain  public.asset_domain not null
);

insert into public.asset_categories (code, label, domain) values
  ('building', 'Building', 'terrestrial'), ('bridge', 'Bridge', 'terrestrial'),
  ('highway', 'Highway', 'terrestrial'), ('railway', 'Railway', 'terrestrial'),
  ('airport', 'Airport', 'terrestrial'), ('port', 'Port', 'terrestrial'),
  ('dam', 'Dam', 'terrestrial'), ('power_station', 'Power station', 'terrestrial'),
  ('solar_farm', 'Solar farm', 'terrestrial'), ('wind_farm', 'Wind farm', 'terrestrial'),
  ('transmission_network', 'Electricity transmission network', 'terrestrial'),
  ('telecommunications', 'Telecommunications infrastructure', 'terrestrial'),
  ('industrial_facility', 'Industrial facility', 'terrestrial'),
  ('launch_facility', 'Launch facility', 'terrestrial'),
  ('satellite', 'Satellite', 'orbital'), ('space_station', 'Space station', 'orbital')
on conflict (code) do nothing;

create table if not exists public.infrastructure_assets (
  id               uuid primary key default extensions.gen_random_uuid(),
  organisation_id  uuid not null references public.organisations (id) on delete cascade,
  name             text not null check (char_length(name) between 1 and 200),
  category         text not null references public.asset_categories (code),
  -- Terrestrial assets: WGS84 point and optional boundary. Orbital assets have
  -- no fixed location; their state lives in satellite_profiles/orbital_observations.
  location         extensions.geography(Point, 4326),
  boundary         extensions.geography(MultiPolygon, 4326),
  elevation_m      double precision,
  criticality      smallint check (criticality between 1 and 5),
  description      text,
  status           text not null default 'active' check (status in ('active', 'archived')),
  created_by       uuid references public.profiles (id) on delete set null,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  archived_at      timestamptz
);
create index if not exists infrastructure_assets_org_idx on public.infrastructure_assets (organisation_id, status);
create index if not exists infrastructure_assets_location_gix on public.infrastructure_assets using gist (location);
create index if not exists infrastructure_assets_boundary_gix on public.infrastructure_assets using gist (boundary);
create or replace trigger infrastructure_assets_touch before update on public.infrastructure_assets
  for each row execute function private.touch_updated_at();

-- Engineering specification: dimensions, materials, thresholds, tolerances.
-- Kept as typed key/value rows with units so that values are never unitless.
create table if not exists public.asset_specifications (
  id          uuid primary key default extensions.gen_random_uuid(),
  asset_id    uuid not null references public.infrastructure_assets (id) on delete cascade,
  kind        text not null check (kind in ('dimension', 'material', 'operational_threshold', 'environmental_tolerance', 'sensor', 'other')),
  parameter   text not null,
  value_num   double precision,
  value_text  text,
  unit        text,
  source      text,
  created_at  timestamptz not null default now(),
  check (value_num is not null or value_text is not null)
);
create index if not exists asset_specifications_asset_idx on public.asset_specifications (asset_id);

create table if not exists public.asset_vulnerabilities (
  id            uuid primary key default extensions.gen_random_uuid(),
  asset_id      uuid not null references public.infrastructure_assets (id) on delete cascade,
  hazard_type   text not null,
  parameter     text not null,
  threshold     double precision,
  unit          text,
  basis         text not null default 'user_supplied' check (basis in ('user_supplied', 'engineering_standard', 'empirical', 'model')),
  notes         text,
  created_at    timestamptz not null default now()
);
create index if not exists asset_vulnerabilities_asset_idx on public.asset_vulnerabilities (asset_id);

create table if not exists public.asset_incidents (
  id           uuid primary key default extensions.gen_random_uuid(),
  asset_id     uuid not null references public.infrastructure_assets (id) on delete cascade,
  occurred_at  timestamptz not null,
  hazard_type  text,
  description  text not null,
  created_at   timestamptz not null default now()
);
create index if not exists asset_incidents_asset_idx on public.asset_incidents (asset_id);

create table if not exists public.satellite_profiles (
  id                     uuid primary key default extensions.gen_random_uuid(),
  asset_id               uuid not null unique references public.infrastructure_assets (id) on delete cascade,
  organisation_id        uuid not null references public.organisations (id) on delete cascade,
  norad_id               integer check (norad_id > 0),
  international_designator text,
  mass_kg                double precision check (mass_kg > 0),
  cross_section_m2       double precision check (cross_section_m2 > 0),
  drag_coefficient       double precision check (drag_coefficient > 0),
  operational_notes      text,
  created_at             timestamptz not null default now(),
  updated_at             timestamptz not null default now()
);
create index if not exists satellite_profiles_org_idx on public.satellite_profiles (organisation_id);
create index if not exists satellite_profiles_norad_idx on public.satellite_profiles (norad_id);
create or replace trigger satellite_profiles_touch before update on public.satellite_profiles
  for each row execute function private.touch_updated_at();

-- Keep satellite_profiles.organisation_id consistent with its asset.
create or replace function private.satellite_profile_org_matches()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (select 1 from public.infrastructure_assets a
                 where a.id = new.asset_id and a.organisation_id = new.organisation_id) then
    raise exception 'satellite profile organisation must match its asset organisation' using errcode = '23514';
  end if;
  return new;
end; $$;
drop trigger if exists satellite_profiles_org_check on public.satellite_profiles;
create trigger satellite_profiles_org_check before insert or update on public.satellite_profiles
  for each row execute function private.satellite_profile_org_matches();

-- Spatial query helper. SECURITY INVOKER: RLS on infrastructure_assets applies,
-- so callers only ever see their own organisation's assets.
create or replace function public.assets_within_radius(lat double precision, lon double precision, radius_m double precision)
returns setof public.infrastructure_assets
language sql stable security invoker
set search_path = ''
as $$
  select a.* from public.infrastructure_assets a
  where a.location is not null
    and a.status = 'active'
    and extensions.st_dwithin(a.location, extensions.st_setsrid(extensions.st_makepoint(lon, lat), 4326)::extensions.geography, radius_m);
$$;

-- Read-friendly view exposing lat/lon for the web client (security_invoker so RLS applies).
create or replace view public.infrastructure_assets_geo
with (security_invoker = true) as
select a.id, a.organisation_id, a.name, a.category, c.domain, a.status, a.criticality,
       a.elevation_m, a.description, a.created_at, a.updated_at,
       extensions.st_y(a.location::extensions.geometry) as latitude,
       extensions.st_x(a.location::extensions.geometry) as longitude
from public.infrastructure_assets a
join public.asset_categories c on c.code = a.category;
