-- Phase 4.5 RLS / integrity tests: durable jobs (claim, lease, heartbeat, cancel, recovery, de-duplication) and
-- controlled model deployment (promotion gate, one active model, rollback, audit). Self-contained, rolled back.
\set ON_ERROR_STOP on
begin;
insert into auth.users (id, email) values
  ('91111111-1111-4111-8111-111111111111', 'p45.analyst.a@test.local'),
  ('92222222-2222-4222-8222-222222222222', 'p45.analyst2.a@test.local'),
  ('93333333-3333-4333-8333-333333333333', 'p45.super@test.local'),
  ('94444444-4444-4444-8444-444444444444', 'p45.admin.b@test.local');
update public.profiles set is_super_admin = true where id = '93333333-3333-4333-8333-333333333333';
insert into public.organisations (id, name, slug) values
  ('a5aaaaaa-0000-4000-a000-000000000001', 'P45 Org A', 'p45-org-a'), ('b5bbbbbb-0000-4000-a000-000000000002', 'P45 Org B', 'p45-org-b');
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'analyst'),
  ('a5aaaaaa-0000-4000-a000-000000000001', '92222222-2222-4222-8222-222222222222', 'analyst'),
  ('b5bbbbbb-0000-4000-a000-000000000002', '94444444-4444-4444-8444-444444444444', 'org_admin');

create temp table _r (test text, passed boolean);
grant all on _r to authenticated, anon;
create temp table _rb (r jsonb); grant all on _rb to authenticated;
create or replace function pg_temp.act_as(uid uuid) returns void language plpgsql as $$
begin execute 'reset role'; perform set_config('request.jwt.claim.sub', uid::text, true); execute 'set local role authenticated'; end $$;
create or replace function pg_temp.raises(sql text, codes text[]) returns boolean language plpgsql as $$
begin execute sql; return false;
exception when others then return sqlstate = any(codes); end $$;

-- ---------------------------------------------------------------- submission (analyst A)
select pg_temp.act_as('91111111-1111-4111-8111-111111111111');
insert into public.analysis_jobs (id, organisation_id, user_id, job_type, input_parameters) values
  ('a5c10000-0000-4000-a000-000000000001'::uuid, 'a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'flood_detection', '{"bbox": [91, 26, 91.1, 26.1]}');
insert into _r select 'J01 identical active analysis by the same user is rejected', pg_temp.raises(
  $$insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters) values
    ('a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'flood_detection', '{"bbox": [91, 26, 91.1, 26.1]}')$$, array['23505']);
insert into _r select 'J02 a user cannot submit a pre-claimed job or raise its retry budget', pg_temp.raises(
  $$insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters, max_attempts) values
    ('a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'flood_detection', '{"x": 1}', 5)$$, array['42501'])
  and pg_temp.raises(
  $$insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters, lease_expires_at) values
    ('a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'flood_detection', '{"x": 2}', now())$$, array['42501']);
insert into _r select 'J03 users cannot claim, heartbeat or recover jobs', pg_temp.raises(
  $$select * from public.claim_analysis_jobs('evil', 60, 1, array['flood_detection'])$$, array['42501'])
  and pg_temp.raises($$select public.recover_expired_analysis_jobs(array['flood_detection'])$$, array['42501'])
  and pg_temp.raises($$select public.heartbeat_analysis_job('a5c10000-0000-4000-a000-000000000001'::uuid, 'evil', 60)$$, array['42501']);
insert into _r select 'J04 users cannot alter lease columns',
  pg_temp.raises($$update public.analysis_jobs set max_attempts = 5 where id = 'a5c10000-0000-4000-a000-000000000001'::uuid$$, array['42501'])
  and pg_temp.raises($$update public.analysis_jobs set lease_expires_at = now() + interval '1 day' where id = 'a5c10000-0000-4000-a000-000000000001'::uuid$$, array['42501']);
select pg_temp.act_as('92222222-2222-4222-8222-222222222222');
insert into public.analysis_jobs (id, organisation_id, user_id, job_type, input_parameters) values
  ('a5c10000-0000-4000-a000-000000000002'::uuid, 'a5aaaaaa-0000-4000-a000-000000000001', '92222222-2222-4222-8222-222222222222', 'flood_detection', '{"bbox": [91, 26, 91.1, 26.1]}');
insert into _r select 'J05 another user may submit the same parameters', exists (select 1 from public.analysis_jobs where id = 'a5c10000-0000-4000-a000-000000000002'::uuid);

-- ---------------------------------------------------------------- worker (service role = owner here)
reset role;
create temp table _claimed as select * from public.claim_analysis_jobs('w1', 60, 1, array['flood_detection']);
insert into _r select 'J06 claim takes the oldest queued job, once, with a lease',
  (select count(*) = 1 and bool_and(status = 'processing' and attempts = 1 and worker_id = 'w1' and lease_expires_at > now()) from _claimed)
  and (select id from _claimed) = 'a5c10000-0000-4000-a000-000000000001'::uuid;
insert into _r select 'J07 a concurrent claim never returns the same job',
  not exists (select 1 from public.claim_analysis_jobs('w2', 60, 5, array['flood_detection']) c where c.id = 'a5c10000-0000-4000-a000-000000000001'::uuid);
-- (a statement cannot see changes made by functions it calls: call first, check in the next statement)
create temp table _hb as select public.heartbeat_analysis_job('a5c10000-0000-4000-a000-000000000001'::uuid, 'w1', 120, '{"stage": "download", "progress": 0.3}') as own,
  public.heartbeat_analysis_job('a5c10000-0000-4000-a000-000000000001'::uuid, 'intruder', 120) as other;
insert into _r select 'J08 heartbeat extends the lease, records the stage, and detects loss of ownership',
  (select own = 'processing' and other = 'lost' from _hb)
  and (select checkpoint ->> 'stage' = 'download' and progress = 0.3 from public.analysis_jobs where id = 'a5c10000-0000-4000-a000-000000000001'::uuid);
-- interruption: lease expires (worker process stopped)
update public.analysis_jobs set lease_expires_at = now() - interval '1 second' where id = 'a5c10000-0000-4000-a000-000000000001'::uuid;
create temp table _rec1 as select public.recover_expired_analysis_jobs(array['flood_detection']) as r;
insert into _r select 'J09 an expired lease is requeued while retries remain',
  (select (r ->> 'requeued')::int >= 1 from _rec1)
  and (select status = 'queued' and worker_id is null and attempts = 1 and checkpoint ? 'recovered_at' from public.analysis_jobs where id = 'a5c10000-0000-4000-a000-000000000001'::uuid);
create temp table _again as select * from public.claim_analysis_jobs('w3', 60, 5, array['flood_detection']);
update public.analysis_jobs set lease_expires_at = now() - interval '1 second' where id = 'a5c10000-0000-4000-a000-000000000001'::uuid;
create temp table _rec2 as select public.recover_expired_analysis_jobs(array['flood_detection']) as r;
insert into _r select 'J10 after the last retry an interruption fails explicitly (no partial result)',
  (select attempts from _again where id = 'a5c10000-0000-4000-a000-000000000001'::uuid) = 2
  and (select (r ->> 'failed')::int >= 1 from _rec2)
  and (select status = 'failed' and error ->> 'type' = 'Interrupted' from public.analysis_jobs where id = 'a5c10000-0000-4000-a000-000000000001'::uuid)
  and not exists (select 1 from public.analysis_results where job_id = 'a5c10000-0000-4000-a000-000000000001'::uuid);
select pg_temp.act_as('91111111-1111-4111-8111-111111111111');
insert into _r select 'J11 a failed job no longer blocks resubmission (de-duplication is for active jobs only)', not pg_temp.raises(
  $$insert into public.analysis_jobs (organisation_id, user_id, job_type, input_parameters) values
    ('a5aaaaaa-0000-4000-a000-000000000001', '91111111-1111-4111-8111-111111111111', 'flood_detection', '{"bbox": [91, 26, 91.1, 26.1]}')$$, array['23505', '42501']);
-- cancellation is seen by the worker's heartbeat
select public.cancel_analysis_job('a5c10000-0000-4000-a000-000000000002'::uuid);
reset role;
insert into _r select 'J12 the worker heartbeat reports a user cancellation',
  public.heartbeat_analysis_job('a5c10000-0000-4000-a000-000000000002'::uuid, coalesce((select worker_id from public.analysis_jobs where id = 'a5c10000-0000-4000-a000-000000000002'::uuid), 'w3'), 60) = 'cancelled';
select pg_temp.act_as('94444444-4444-4444-8444-444444444444');
insert into _r select 'J13 org B cannot see or cancel org A jobs',
  (select count(*) from public.analysis_jobs where organisation_id = 'a5aaaaaa-0000-4000-a000-000000000001') = 0
  and pg_temp.raises($$select public.cancel_analysis_job('a5c10000-0000-4000-a000-000000000002'::uuid)$$, array['P0002']);

-- ---------------------------------------------------------------- model deployment
reset role;
select pg_temp.act_as('91111111-1111-4111-8111-111111111111');
insert into _r select 'J14 a non-super-admin cannot activate a model', pg_temp.raises(
  $$select public.activate_model('AETHER-FLD-001', 'fld001-sar-logistic', '0.1.0', 'test activation reason')$$, array['42501']);
insert into _r select 'J15 users cannot write deployments or decisions directly', pg_temp.raises(
  $$insert into public.model_deployments (engine, model_id, version, reason) values ('AETHER-FLD-001', 'fld001-sar-logistic', '0.1.0', 'x')$$, array['42501'])
  and pg_temp.raises($$insert into public.model_promotion_decisions (model_id, version, decision, criteria, rule) values
    ('fld001-sar-logistic', '0.1.0', 'rejected', '{}', 'x')$$, array['42501']);
select pg_temp.act_as('93333333-3333-4333-8333-333333333333');
insert into _r select 'J16 even a super-admin cannot activate a model without a passing promotion decision', pg_temp.raises(
  $$select public.activate_model('AETHER-FLD-001', 'fld001-sar-logistic', '0.1.0', 'test activation reason')$$, array['42501']);
reset role;
insert into _r select 'J17 a "promoted" decision must have all criteria passing', pg_temp.raises(
  $$insert into public.model_promotion_decisions (model_id, version, decision, criteria, rule) values
    ('fld001-sar-logistic', '0.1.0', 'promoted', '{"all_pass": false}', 'docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_CRITERIA.md')$$, array['23514']);
insert into public.model_promotion_decisions (model_id, version, decision, criteria, rule) values
  ('fld001-sar-logistic', '0.1.0', 'promoted', '{"all_pass": true}', 'test'),
  ('fld001-sar-random-forest', '0.1.0', 'promoted', '{"all_pass": true}', 'test');
select pg_temp.act_as('93333333-3333-4333-8333-333333333333');
select public.activate_model('AETHER-FLD-001', 'fld001-sar-logistic', '0.1.0', 'first activation for test');
select public.activate_model('AETHER-FLD-001', 'fld001-sar-random-forest', '0.1.0', 'second activation for test');
insert into _r select 'J18 exactly one active model per engine; the previous one is kept',
  (select count(*) from public.model_deployments where engine = 'AETHER-FLD-001' and active) = 1
  and (select model_id from public.model_deployments where engine = 'AETHER-FLD-001' and active) = 'fld001-sar-random-forest'
  and exists (select 1 from public.model_deployments where model_id = 'fld001-sar-logistic' and not active and deactivated_at is not null);
insert into _rb select public.rollback_model('AETHER-FLD-001', 'test rollback');
insert into _r select 'J19 rollback restores the previous model',
  (select (r ->> 'now_active') = 'fld001-sar-logistic@0.1.0' from _rb)
  and (select model_id from public.model_deployments where engine = 'AETHER-FLD-001' and active) = 'fld001-sar-logistic';
reset role;
insert into _r select 'J20 activations and rollbacks are audited',
  (select count(*) from public.audit_logs where action in ('model.activate', 'model.rollback') and actor_id = '93333333-3333-4333-8333-333333333333') = 3;
select pg_temp.act_as('94444444-4444-4444-8444-444444444444');
insert into _r select 'J21 signed-in users can see which model is active', exists (select 1 from public.model_deployments where active);
insert into _r select 'J22 schema report shows Phase 4.5 applied', (public.aether_schema_report() ->> 'phase45_reliability')::boolean
  and (public.aether_schema_report() ->> 'phase4_earth_ai')::boolean;
reset role;
set local role anon;
insert into _r select 'J23 anonymous cannot read deployments or the schema report', pg_temp.raises($$select 1 from public.model_deployments$$, array['42501'])
  and pg_temp.raises($$select public.aether_schema_report()$$, array['42501']);

reset role;
select pg_temp.act_as('94444444-4444-4444-8444-444444444444');
insert into _r select 'J24 (4.6) asset map accepts the 40°×40° overview box and still rejects larger boxes',
  not pg_temp.raises($$select count(*) from public.assets_in_bbox(60, 0, 100, 40)$$, array['22023'])
  and pg_temp.raises($$select count(*) from public.assets_in_bbox(0, 0, 80, 50)$$, array['22023']);
reset role;
select test, case when passed then 'PASS' else 'FAIL' end as result from _r order by test;
do $$
declare n int; f int;
begin
  select count(*), count(*) filter (where not passed) into n, f from _r;
  if f > 0 then raise exception '% of % Phase 4.5 tests FAILED', f, n; end if;
  raise notice '% of % Phase 4.5 RLS tests passed', n, n;
end $$;
