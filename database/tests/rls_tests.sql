-- =============================================================================
-- RLS / tenant-isolation acceptance tests. Run on a disposable database after
-- supabase_stub.sql + migrations + policies + reference seed.
-- Any failed assertion raises an exception and aborts with a non-zero exit.
-- =============================================================================
\set ON_ERROR_STOP on
begin;

-- Fixtures (inserted as the migration owner, which is not subject to RLS)
insert into auth.users (id, email) values
  ('11111111-1111-4111-8111-111111111111', 'admin.a@test.local'),
  ('22222222-2222-4222-8222-222222222222', 'viewer.a@test.local'),
  ('33333333-3333-4333-8333-333333333333', 'admin.b@test.local'),
  ('44444444-4444-4444-8444-444444444444', 'super@test.local'),
  ('55555555-5555-4555-8555-555555555555', 'analyst.a@test.local');
update public.profiles set is_super_admin = true where id = '44444444-4444-4444-8444-444444444444';
insert into public.organisations (id, name, slug) values
  ('aaaaaaaa-0000-4000-a000-000000000001', 'Test Org A', 'test-org-a'),
  ('bbbbbbbb-0000-4000-a000-000000000002', 'Test Org B', 'test-org-b');
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('aaaaaaaa-0000-4000-a000-000000000001', '11111111-1111-4111-8111-111111111111', 'org_admin'),
  ('aaaaaaaa-0000-4000-a000-000000000001', '22222222-2222-4222-8222-222222222222', 'viewer'),
  ('aaaaaaaa-0000-4000-a000-000000000001', '55555555-5555-4555-8555-555555555555', 'analyst'),
  ('bbbbbbbb-0000-4000-a000-000000000002', '33333333-3333-4333-8333-333333333333', 'org_admin');
insert into public.infrastructure_assets (id, organisation_id, name, category, location, created_by) values
  ('a0000000-0000-4000-a000-0000000000a1', 'aaaaaaaa-0000-4000-a000-000000000001', 'A substation', 'power_station',
    extensions.st_setsrid(extensions.st_makepoint(79.9, 23.1), 4326)::extensions.geography, '11111111-1111-4111-8111-111111111111'),
  ('b0000000-0000-4000-a000-0000000000b1', 'bbbbbbbb-0000-4000-a000-000000000002', 'B port', 'port',
    extensions.st_setsrid(extensions.st_makepoint(72.8, 18.9), 4326)::extensions.geography, '33333333-3333-4333-8333-333333333333');

create temp table _results (test text, passed boolean);
grant all on _results to authenticated, anon;

-- Helper: act as a user
create or replace function pg_temp.act_as(uid uuid) returns void language plpgsql as $$
begin
  perform set_config('request.jwt.claim.sub', uid::text, true);
  execute 'set local role authenticated';
end $$;

-- T1 Org A admin sees only Org A assets
select pg_temp.act_as('11111111-1111-4111-8111-111111111111');
insert into _results select 'T01 org A admin sees exactly 1 asset (own org)', count(*) = 1 from public.infrastructure_assets;
insert into _results select 'T02 org A admin cannot see org B asset', count(*) = 0 from public.infrastructure_assets where organisation_id = 'bbbbbbbb-0000-4000-a000-000000000002';
insert into _results select 'T03 org A admin sees only org A', count(*) = 1 from public.organisations;
insert into _results select 'T04 spatial query respects RLS', count(*) = 0 from public.assets_within_radius(18.9, 72.8, 50000);
insert into _results select 'T05 geo view respects RLS', count(*) = 1 from public.infrastructure_assets_geo;

-- T6 Org A admin cannot insert into Org B
do $$ begin
  insert into public.infrastructure_assets (organisation_id, name, category, created_by)
  values ('bbbbbbbb-0000-4000-a000-000000000002', 'Injected', 'port', '11111111-1111-4111-8111-111111111111');
  insert into _results values ('T06 cross-tenant insert blocked', false);
exception when insufficient_privilege then insert into _results values ('T06 cross-tenant insert blocked', true);
end $$;

-- T7 Org A admin cannot update Org B asset (silently affects 0 rows)
with u as (update public.infrastructure_assets set name = 'hacked' where id = 'b0000000-0000-4000-a000-0000000000b1' returning 1)
insert into _results select 'T07 cross-tenant update affects 0 rows', count(*) = 0 from u;

-- T8 Org admin cannot escalate to super admin
do $$ begin
  update public.profiles set is_super_admin = true where id = '11111111-1111-4111-8111-111111111111';
  insert into _results values ('T08 self-escalation to super admin blocked', false);
exception when insufficient_privilege then insert into _results values ('T08 self-escalation to super admin blocked', true);
end $$;

-- T9 Org A admin can insert a valid asset in own org
insert into public.infrastructure_assets (organisation_id, name, category, created_by)
values ('aaaaaaaa-0000-4000-a000-000000000001', 'New A asset', 'bridge', '11111111-1111-4111-8111-111111111111');
insert into _results select 'T09 org admin can register asset in own org', count(*) = 2 from public.infrastructure_assets;

-- T10 Org A admin cannot add self to Org B
do $$ begin
  insert into public.organisation_memberships (organisation_id, user_id, role)
  values ('bbbbbbbb-0000-4000-a000-000000000002', '11111111-1111-4111-8111-111111111111', 'org_admin');
  insert into _results values ('T10 cannot join another org', false);
exception when insufficient_privilege then insert into _results values ('T10 cannot join another org', true);
end $$;
reset role;

-- Viewer
select pg_temp.act_as('22222222-2222-4222-8222-222222222222');
insert into _results select 'T11 viewer can read own org assets', count(*) = 2 from public.infrastructure_assets;
do $$ begin
  insert into public.infrastructure_assets (organisation_id, name, category, created_by)
  values ('aaaaaaaa-0000-4000-a000-000000000001', 'Viewer asset', 'bridge', '22222222-2222-4222-8222-222222222222');
  insert into _results values ('T12 viewer cannot register assets', false);
exception when insufficient_privilege then insert into _results values ('T12 viewer cannot register assets', true);
end $$;
do $$ begin
  insert into public.analysis_jobs (organisation_id, user_id, job_type)
  values ('aaaaaaaa-0000-4000-a000-000000000001', '22222222-2222-4222-8222-222222222222', 'orbital.propagate');
  insert into _results values ('T13 viewer cannot queue analyses', false);
exception when insufficient_privilege then insert into _results values ('T13 viewer cannot queue analyses', true);
end $$;
with u as (update public.organisation_memberships set role = 'org_admin' where user_id = '22222222-2222-4222-8222-222222222222' returning 1)
insert into _results select 'T14 viewer cannot promote self', count(*) = 0 from u;
reset role;

-- Analyst
select pg_temp.act_as('55555555-5555-4555-8555-555555555555');
insert into public.analysis_jobs (id, organisation_id, user_id, job_type)
values ('c0000000-0000-4000-a000-0000000000c1', 'aaaaaaaa-0000-4000-a000-000000000001', '55555555-5555-4555-8555-555555555555', 'orbital.propagate');
insert into _results select 'T15 analyst can queue analysis', count(*) = 1 from public.analysis_jobs;
do $$ begin
  insert into public.analysis_jobs (organisation_id, user_id, job_type, status)
  values ('aaaaaaaa-0000-4000-a000-000000000001', '55555555-5555-4555-8555-555555555555', 'orbital.propagate', 'completed');
  insert into _results values ('T16 cannot insert pre-completed job', false);
exception when insufficient_privilege then insert into _results values ('T16 cannot insert pre-completed job', true);
end $$;
do $$ declare n int; begin
  -- Since Phase 2 only (title, saved) are user-updatable: forging status is rejected outright (or affects 0 rows).
  with u as (update public.analysis_jobs set status = 'completed' returning 1) select count(*) into n from u;
  insert into _results values ('T17 analyst cannot forge job status', n = 0);
exception when insufficient_privilege then insert into _results values ('T17 analyst cannot forge job status', true);
end $$;
select public.cancel_analysis_job('c0000000-0000-4000-a000-0000000000c1');
insert into _results select 'T18 analyst can cancel via function', status = 'cancelled' from public.analysis_jobs where id = 'c0000000-0000-4000-a000-0000000000c1';
do $$ begin
  insert into public.environmental_observations (source_id, parameter, value, unit, data_class, observed_at)
  values ('noaa-swpc-kp', 'kp_index', 9, '1', 'observed', now());
  insert into _results values ('T19 users cannot write observations', false);
exception when insufficient_privilege then insert into _results values ('T19 users cannot write observations', true);
end $$;
insert into _results select 'T20 analyst can read reference catalogue', count(*) > 0 from public.data_sources;
insert into _results select 'T21 analyst cannot read system health', count(*) = 0 from public.system_health;
reset role;

-- Org B admin
select pg_temp.act_as('33333333-3333-4333-8333-333333333333');
insert into _results select 'T22 org B cannot see org A jobs', count(*) = 0 from public.analysis_jobs;
insert into _results select 'T23 org B sees only own profile set', count(*) = 1 from public.profiles;
do $$ begin
  perform public.cancel_analysis_job('c0000000-0000-4000-a000-0000000000c1');
  insert into _results values ('T24 org B cannot cancel org A job', false);
exception when no_data_found then insert into _results values ('T24 org B cannot cancel org A job', true);
end $$;
reset role;

-- Super admin
select pg_temp.act_as('44444444-4444-4444-8444-444444444444');
insert into _results select 'T25 super admin sees all organisations', count(*) = 2 from public.organisations;
insert into _results select 'T26 super admin sees all assets', count(*) = 3 from public.infrastructure_assets;
reset role;

-- Anonymous
set local role anon;
do $$ begin
  perform count(*) from public.infrastructure_assets;
  insert into _results values ('T27 anon has no table access', false);
exception when insufficient_privilege then insert into _results values ('T27 anon has no table access', true);
end $$;
reset role;

-- Last-admin guard
select pg_temp.act_as('33333333-3333-4333-8333-333333333333');
do $$ begin
  delete from public.organisation_memberships where user_id = '33333333-3333-4333-8333-333333333333';
  insert into _results values ('T28 last org admin cannot be removed', false);
exception when check_violation then insert into _results values ('T28 last org admin cannot be removed', true);
end $$;
reset role;

\echo '----- RLS test results -----'
select (case when passed then 'PASS' else 'FAIL' end) as result, test from _results order by test;
do $$ declare f int; t int; begin
  select count(*) filter (where not passed), count(*) into f, t from _results;
  raise notice '% of % RLS tests passed', t - f, t;
  if f > 0 then raise exception '% RLS test(s) failed', f; end if;
end $$;
rollback;
