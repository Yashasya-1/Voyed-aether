-- =============================================================================
-- Voyed Aether — Migration 0001: extensions, schemas and enumerated types
-- Target: Supabase Postgres (15+/17) with PostGIS. Idempotent where practical.
-- =============================================================================

-- Supabase installs extensions into the `extensions` schema. We do the same so
-- that the migration behaves identically on Supabase and on plain Postgres.
create schema if not exists extensions;
create extension if not exists postgis with schema extensions;
create extension if not exists pgcrypto with schema extensions;

-- `private` holds security helper functions. It is NOT exposed through the
-- Supabase Data API (PostgREST only exposes `public` by default).
create schema if not exists private;

-- Supabase already grants this; repeated here so plain Postgres behaves the same.
do $$ begin
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    grant usage on schema extensions to authenticated, service_role;
  end if;
end $$;

-- -----------------------------------------------------------------------------
-- Enumerated types
-- -----------------------------------------------------------------------------
do $$ begin
  create type public.org_role as enum ('org_admin', 'analyst', 'viewer');
exception when duplicate_object then null; end $$;

-- Every stored scientific value carries one of these classes so the UI can
-- never present a forecast, historical or simulated value as a live observation.
do $$ begin
  create type public.data_class as enum ('observed', 'forecast', 'historical', 'simulated', 'derived');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.job_status as enum ('queued', 'processing', 'completed', 'failed', 'cancelled');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.risk_class as enum ('low', 'moderate', 'high', 'severe', 'insufficient_information');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.asset_domain as enum ('terrestrial', 'orbital');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.alert_severity as enum ('info', 'advisory', 'watch', 'warning', 'critical');
exception when duplicate_object then null; end $$;

do $$ begin
  create type public.engine_status as enum ('planned', 'in_development', 'experimental', 'validated', 'deprecated');
exception when duplicate_object then null; end $$;

-- Generic updated_at trigger
create or replace function private.touch_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  return new;
end;
$$;
