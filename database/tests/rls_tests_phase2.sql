-- Phase 2 RLS tests (run after rls_tests.sql setup conventions; self-contained fixtures).
\set ON_ERROR_STOP on
begin;
insert into auth.users (id, email) values
  ('61111111-1111-4111-8111-111111111111', 'p2.admin.a@test.local'),
  ('62222222-2222-4222-8222-222222222222', 'p2.viewer.a@test.local'),
  ('63333333-3333-4333-8333-333333333333', 'p2.admin.b@test.local'),
  ('64444444-4444-4444-8444-444444444444', 'p2.super@test.local');
update public.profiles set is_super_admin = true where id = '64444444-4444-4444-8444-444444444444';
insert into public.organisations (id, name, slug) values
  ('a2aaaaaa-0000-4000-a000-000000000001', 'P2 Org A', 'p2-org-a'), ('b2bbbbbb-0000-4000-a000-000000000002', 'P2 Org B', 'p2-org-b');
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('a2aaaaaa-0000-4000-a000-000000000001', '61111111-1111-4111-8111-111111111111', 'org_admin'),
  ('a2aaaaaa-0000-4000-a000-000000000001', '62222222-2222-4222-8222-222222222222', 'viewer'),
  ('b2bbbbbb-0000-4000-a000-000000000002', '63333333-3333-4333-8333-333333333333', 'org_admin');
insert into public.analysis_jobs (id, organisation_id, user_id, job_type, status) values
  ('a2000000-0000-4000-a000-0000000000a1', 'a2aaaaaa-0000-4000-a000-000000000001', '61111111-1111-4111-8111-111111111111', 'atmospheric_point', 'completed'),
  ('b2000000-0000-4000-a000-0000000000b1', 'b2bbbbbb-0000-4000-a000-000000000002', '63333333-3333-4333-8333-333333333333', 'atmospheric_point', 'completed');
insert into public.analysis_results (job_id, organisation_id, result, data_class) values
  ('a2000000-0000-4000-a000-0000000000a1', 'a2aaaaaa-0000-4000-a000-000000000001', '{"private": "A"}', 'derived'),
  ('b2000000-0000-4000-a000-0000000000b1', 'b2bbbbbb-0000-4000-a000-000000000002', '{"private": "B"}', 'derived');
insert into public.environmental_detections (event_key, organisation_id, job_id, engine, engine_version, event_type, period_start, period_end, methodology) values
  ('ENV-A', 'a2aaaaaa-0000-4000-a000-000000000001', 'a2000000-0000-4000-a000-0000000000a1', 'AETHER-ENV-001', '0.2.0', 'extreme_heat', now(), now(), 'test'),
  ('ENV-B', 'b2bbbbbb-0000-4000-a000-000000000002', 'b2000000-0000-4000-a000-0000000000b1', 'AETHER-ENV-001', '0.2.0', 'extreme_heat', now(), now(), 'test'),
  ('SW-GLOBAL', null, null, 'AETHER-SW-001', '0.2.0', 'geomagnetic_storm', now(), now(), 'test');
insert into public.ingestion_runs (source_id, status) values ('noaa-swpc', 'ok');
insert into public.satellite_catalogue (norad_id, object_name) values (25544, 'ISS (ZARYA)');
insert into auth.users (id, email) values ('69999999-9999-4999-8999-999999999999', 'late.user@test.local');

create temp table _r (test text, passed boolean);
grant all on _r to authenticated, anon;
create or replace function pg_temp.act_as(uid uuid) returns void language plpgsql as $$
begin perform set_config('request.jwt.claim.sub', uid::text, true); execute 'set local role authenticated'; end $$;

select pg_temp.act_as('61111111-1111-4111-8111-111111111111');
insert into _r select 'P01 org A sees only own analysis results', count(*) = 1 and bool_and(result->>'private' = 'A') from public.analysis_results;
insert into _r select 'P02 org A sees own + global detections only', count(*) = 2 from public.environmental_detections;
insert into _r select 'P03 org admin cannot read ingestion logs', count(*) = 0 from public.ingestion_runs;
insert into _r select 'P04 catalogue readable', count(*) = 1 from public.satellite_catalogue;
with u as (update public.analysis_jobs set title = 'Heat study', saved = true where id = 'a2000000-0000-4000-a000-0000000000a1' returning 1)
insert into _r select 'P05 member can save own org analysis', count(*) = 1 from u;
do $$ begin
  update public.analysis_jobs set status = 'failed' where id = 'a2000000-0000-4000-a000-0000000000a1';
  insert into _r values ('P06 status column not updatable by users', false);
exception when insufficient_privilege then insert into _r values ('P06 status column not updatable by users', true); end $$;
with u as (update public.analysis_jobs set title = 'hijack' where id = 'b2000000-0000-4000-a000-0000000000b1' returning 1)
insert into _r select 'P07 cannot rename another org analysis', count(*) = 0 from u;
do $$ begin
  insert into public.environmental_detections (event_key, engine, engine_version, event_type, period_start, period_end, methodology)
  values ('FORGED', 'x', '0', 'x', now(), now(), 'x');
  insert into _r values ('P08 users cannot forge detections', false);
exception when insufficient_privilege then insert into _r values ('P08 users cannot forge detections', true); end $$;
reset role;

select pg_temp.act_as('62222222-2222-4222-8222-222222222222');
with u as (update public.analysis_jobs set saved = false where id = 'a2000000-0000-4000-a000-0000000000a1' returning 1)
insert into _r select 'P09 viewer cannot modify analyses', count(*) = 0 from u;
insert into _r select 'P10 viewer can read own org results', count(*) = 1 from public.analysis_results;
reset role;

select pg_temp.act_as('63333333-3333-4333-8333-333333333333');
insert into _r select 'P11 org B cannot see org A results', count(*) = 1 and bool_and(result->>'private' = 'B') from public.analysis_results;
reset role;

select pg_temp.act_as('64444444-4444-4444-8444-444444444444');
insert into _r select 'P12 super admin reads ingestion logs', count(*) >= 1 from public.ingestion_runs;
reset role;

set local role anon;
do $$ begin perform count(*) from public.environmental_detections; insert into _r values ('P13 anon blocked', false);
exception when insufficient_privilege then insert into _r values ('P13 anon blocked', true); end $$;
reset role;

-- Retention keeps saved analyses
update public.analysis_jobs set queued_at = now() - interval '400 days';
select public.apply_retention();
insert into _r select 'P14 retention keeps saved analyses, deletes unsaved', (select count(*) from public.analysis_jobs where id in ('a2000000-0000-4000-a000-0000000000a1','b2000000-0000-4000-a000-0000000000b1')) = 1;
insert into _r select 'P15 back-fill covers users created later (trigger)', exists (select 1 from public.profiles where id = '69999999-9999-4999-8999-999999999999');

\echo '----- Phase 2 RLS results -----'
select (case when passed then 'PASS' else 'FAIL' end) as result, test from _r order by test;
do $$ declare f int; t int; begin
  select count(*) filter (where not passed), count(*) into f, t from _r;
  raise notice '% of % Phase 2 RLS tests passed', t - f, t;
  if f > 0 then raise exception '% Phase 2 RLS test(s) failed', f; end if;
end $$;
rollback;
