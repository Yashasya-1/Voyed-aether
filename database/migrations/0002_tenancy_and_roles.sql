-- =============================================================================
-- Voyed Aether — Migration 0002: users, organisations, memberships, permissions
-- =============================================================================

-- Profiles mirror auth.users (Supabase Auth owns credentials; we never store
-- passwords). `is_super_admin` is the platform-level role.
create table if not exists public.profiles (
  id              uuid primary key references auth.users (id) on delete cascade,
  email           text,
  full_name       text,
  is_super_admin  boolean not null default false,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
comment on table public.profiles is 'One row per Supabase Auth user. is_super_admin may only be changed by an existing super administrator or the service role.';

create table if not exists public.organisations (
  id          uuid primary key default extensions.gen_random_uuid(),
  name        text not null check (char_length(name) between 2 and 160),
  slug        text not null unique check (slug ~ '^[a-z0-9][a-z0-9-]{1,62}$'),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  archived_at timestamptz
);

create table if not exists public.organisation_memberships (
  organisation_id uuid not null references public.organisations (id) on delete cascade,
  user_id         uuid not null references public.profiles (id) on delete cascade,
  role            public.org_role not null default 'viewer',
  invited_by      uuid references public.profiles (id) on delete set null,
  created_at      timestamptz not null default now(),
  primary key (organisation_id, user_id)
);
create index if not exists organisation_memberships_user_idx on public.organisation_memberships (user_id);

-- Static role → permission catalogue. The database functions below read from
-- it, so permissions are enforced in one place for both the API and RLS.
create table if not exists public.role_permissions (
  role        public.org_role not null,
  permission  text not null,
  primary key (role, permission)
);

insert into public.role_permissions (role, permission) values
  ('org_admin', 'org.read'), ('org_admin', 'members.manage'), ('org_admin', 'assets.read'),
  ('org_admin', 'assets.write'), ('org_admin', 'monitoring.configure'), ('org_admin', 'analyses.run'),
  ('org_admin', 'reports.read'), ('org_admin', 'reports.write'), ('org_admin', 'alerts.read'),
  ('org_admin', 'alerts.manage'), ('org_admin', 'audit.read'), ('org_admin', 'datasets.read'),
  ('analyst', 'org.read'), ('analyst', 'assets.read'), ('analyst', 'assets.write'),
  ('analyst', 'analyses.run'), ('analyst', 'reports.read'), ('analyst', 'reports.write'),
  ('analyst', 'alerts.read'), ('analyst', 'datasets.read'),
  ('viewer', 'org.read'), ('viewer', 'assets.read'), ('viewer', 'reports.read'), ('viewer', 'alerts.read')
on conflict do nothing;

create or replace trigger profiles_touch before update on public.profiles
  for each row execute function private.touch_updated_at();
create or replace trigger organisations_touch before update on public.organisations
  for each row execute function private.touch_updated_at();

-- -----------------------------------------------------------------------------
-- Security helper functions (SECURITY DEFINER so they can read memberships
-- without recursive RLS evaluation). search_path is pinned to '' to prevent
-- search-path hijacking. They only ever answer questions about auth.uid().
-- -----------------------------------------------------------------------------
create or replace function private.is_super_admin()
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select coalesce((select p.is_super_admin from public.profiles p where p.id = (select auth.uid())), false);
$$;

create or replace function private.is_org_member(org uuid)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1 from public.organisation_memberships m
    where m.organisation_id = org and m.user_id = (select auth.uid())
  );
$$;

create or replace function private.has_org_permission(org uuid, perm text)
returns boolean
language sql stable security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.organisation_memberships m
    join public.role_permissions rp on rp.role = m.role
    where m.organisation_id = org
      and m.user_id = (select auth.uid())
      and rp.permission = perm
  );
$$;

grant usage on schema private to authenticated, anon;
grant execute on function private.is_super_admin(), private.is_org_member(uuid),
  private.has_org_permission(uuid, text) to authenticated;

-- Create a profile automatically when Supabase Auth creates a user.
create or replace function private.handle_new_auth_user()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  insert into public.profiles (id, email, full_name)
  values (new.id, new.email, coalesce(new.raw_user_meta_data ->> 'full_name', null))
  on conflict (id) do nothing;
  return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function private.handle_new_auth_user();

-- Prevent privilege escalation: only a super admin (or a connection that is
-- not an end-user, i.e. the service role / migration owner) may change
-- is_super_admin.
create or replace function private.guard_super_admin_flag()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
begin
  if new.is_super_admin is distinct from old.is_super_admin
     and (select auth.uid()) is not null
     and not private.is_super_admin() then
    raise exception 'insufficient_privilege: only a super administrator may change is_super_admin'
      using errcode = '42501';
  end if;
  return new;
end;
$$;

drop trigger if exists profiles_guard_super_admin on public.profiles;
create trigger profiles_guard_super_admin
  before update on public.profiles
  for each row execute function private.guard_super_admin_flag();

-- Org admins may not grant themselves or others a role outside their own org
-- (enforced by RLS); additionally an org must always keep at least one admin.
create or replace function private.guard_last_org_admin()
returns trigger
language plpgsql security definer
set search_path = ''
as $$
declare remaining int;
begin
  if (tg_op = 'DELETE' and old.role = 'org_admin')
     or (tg_op = 'UPDATE' and old.role = 'org_admin' and new.role <> 'org_admin') then
    select count(*) into remaining from public.organisation_memberships
      where organisation_id = old.organisation_id and role = 'org_admin' and user_id <> old.user_id;
    if remaining = 0 and (select auth.uid()) is not null and not private.is_super_admin() then
      raise exception 'an organisation must retain at least one org_admin' using errcode = '23514';
    end if;
  end if;
  return coalesce(new, old);
end;
$$;

drop trigger if exists memberships_guard_last_admin on public.organisation_memberships;
create trigger memberships_guard_last_admin
  before update or delete on public.organisation_memberships
  for each row execute function private.guard_last_org_admin();
