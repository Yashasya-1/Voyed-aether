-- Phase 4 RLS / integrity tests (self-contained, rolled back).
\set ON_ERROR_STOP on
begin;
insert into auth.users (id, email) values
  ('81111111-1111-4111-8111-111111111111', 'p4.admin.a@test.local'),
  ('82222222-2222-4222-8222-222222222222', 'p4.analyst.a@test.local'),
  ('83333333-3333-4333-8333-333333333333', 'p4.viewer.a@test.local'),
  ('84444444-4444-4444-8444-444444444444', 'p4.admin.b@test.local');
insert into public.organisations (id, name, slug) values
  ('a4aaaaaa-0000-4000-a000-000000000001', 'P4 Org A', 'p4-org-a'), ('b4bbbbbb-0000-4000-a000-000000000002', 'P4 Org B', 'p4-org-b');
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('a4aaaaaa-0000-4000-a000-000000000001', '81111111-1111-4111-8111-111111111111', 'org_admin'),
  ('a4aaaaaa-0000-4000-a000-000000000001', '82222222-2222-4222-8222-222222222222', 'analyst'),
  ('a4aaaaaa-0000-4000-a000-000000000001', '83333333-3333-4333-8333-333333333333', 'viewer'),
  ('b4bbbbbb-0000-4000-a000-000000000002', '84444444-4444-4444-8444-444444444444', 'org_admin');
-- assets (service role / owner)
insert into public.infrastructure_assets (id, organisation_id, name, category, geometry, created_by) values
  ('a4000000-0000-4000-a000-0000000000a1', 'a4aaaaaa-0000-4000-a000-000000000001', 'A road', 'highway', 'SRID=4326;LINESTRING(77.0 28.05, 77.3 28.05)', '82222222-2222-4222-8222-222222222222'),
  ('b4000000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'B plant', 'electrical_substation', 'SRID=4326;POINT(77.05 28.05)', '84444444-4444-4444-8444-444444444444');
-- engine-written results (as the table owner, i.e. like the service role)
insert into public.hazard_events (id, organisation_id, hazard_type, hazard_kind, engine, observed_at, summary) values
  ('a4e00000-0000-4000-a000-0000000000a1', 'a4aaaaaa-0000-4000-a000-000000000001', 'flood', 'observed', 'AETHER-FLD-001', now(), '{"area_km2": 3}'),
  ('b4e00000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'flood', 'observed', 'AETHER-FLD-001', now(), '{"area_km2": 9}');
insert into public.hazard_geometries (event_id, organisation_id, class, geom, area_km2) values
  ('a4e00000-0000-4000-a000-0000000000a1', 'a4aaaaaa-0000-4000-a000-000000000001', 'flood', 'SRID=4326;POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))', 100),
  ('b4e00000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'flood', 'SRID=4326;POLYGON((77.0 28.0, 77.1 28.0, 77.1 28.1, 77.0 28.1, 77.0 28.0))', 100);
insert into public.forecast_records (id, organisation_id, asset_id, issue_time, valid_time, variable, unit, model_id, model_version, value) values
  ('b4f00000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'b4000000-0000-4000-a000-0000000000b1',
   '2026-06-01T00:00Z', '2026-06-02T12:00Z', 'air_temperature_2m', '°C', 'gfs', '1', 44.0);

create temp table _r (test text, passed boolean);
grant all on _r to authenticated, anon;
create or replace function pg_temp.act_as(uid uuid) returns void language plpgsql as $$
begin execute 'reset role'; perform set_config('request.jwt.claim.sub', uid::text, true); execute 'set local role authenticated'; end $$;
create or replace function pg_temp.raises(sql text, codes text[]) returns boolean language plpgsql as $$
begin execute sql; return false;
exception when others then return sqlstate = any(codes); end $$;

-- ---------------------------------------------------------------- integrity (owner)
insert into _r select 'R01 hazard geometry must belong to the event''s organisation', pg_temp.raises(
  $$insert into public.hazard_geometries (event_id, organisation_id, class, geom) values ('a4e00000-0000-4000-a000-0000000000a1',
    'b4bbbbbb-0000-4000-a000-000000000002', 'flood', 'SRID=4326;POINT(77 28)')$$, array['23514']);
insert into _r select 'R02 forecast valid time cannot precede issue time', pg_temp.raises(
  $$insert into public.forecast_records (organisation_id, issue_time, valid_time, variable, unit, model_id, model_version, value)
    values ('a4aaaaaa-0000-4000-a000-000000000001', '2026-06-02', '2026-06-01', 't', 'C', 'm', '1', 1)$$, array['23514']);
insert into _r select 'R03 abstained forecast carries no value and needs a reason', pg_temp.raises(
  $$insert into public.forecast_records (organisation_id, issue_time, valid_time, variable, unit, model_id, model_version, value, status)
    values ('a4aaaaaa-0000-4000-a000-000000000001', '2026-06-01', '2026-06-01', 't', 'C', 'm', '1', 3, 'abstained')$$, array['23514']);
insert into _r select 'R04 calibrated probability requires a calibration record', pg_temp.raises(
  $$insert into public.forecast_uncertainty (forecast_id, organisation_id, type, probability) values
    ('b4f00000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'calibrated_probability', 0.3)$$, array['23514']);
insert into _r select 'R05 a deterministic forecast cannot carry a probability', pg_temp.raises(
  $$insert into public.forecast_uncertainty (forecast_id, organisation_id, type, probability) values
    ('b4f00000-0000-4000-a000-0000000000b1', 'b4bbbbbb-0000-4000-a000-000000000002', 'none', 0.3)$$, array['23514']);
insert into _r select 'R06 exposure prediction must match the asset''s organisation', pg_temp.raises(
  $$insert into public.infrastructure_exposure_predictions (organisation_id, asset_id, hazard_type, exposure_status)
    values ('a4aaaaaa-0000-4000-a000-000000000001', 'b4000000-0000-4000-a000-0000000000b1', 'flood', 'intersects')$$, array['23514']);
insert into _r select 'R07 lead time is computed by the database', (select lead_time_hours = 36 from public.forecast_records where id = 'b4f00000-0000-4000-a000-0000000000b1');
insert into _r select 'R08 pickle artefacts are rejected', pg_temp.raises(
  $$insert into public.model_artefacts (model_version_id, path, format, sha256, bytes)
    select id, 'm.pkl', 'pickle', repeat('a', 64), 10 from public.model_versions limit 1$$, array['23514']);
insert into _r select 'R09 validated status requires metrics and scope', pg_temp.raises(
  $$update public.model_versions set status = 'validated_within_scope', validation_metrics = '{}'::jsonb where model_id = 'fld002-hand-screening'$$, array['23514']);
insert into _r select 'R10 hazard event creation is audited', exists (select 1 from public.audit_logs where target_table = 'hazard_events'
  and target_id = 'a4e00000-0000-4000-a000-0000000000a1' and action = 'hazard_events.insert');
insert into _r select 'R11 retention covers Phase 4 tables', (select public.apply_retention() ?& array['hazard_events', 'forecast_records',
  'environmental_predictions', 'infrastructure_exposure_predictions']);

-- ---------------------------------------------------------------- analyst A
select pg_temp.act_as('82222222-2222-4222-8222-222222222222');
insert into _r select 'R12 model catalogue readable (≥ 21 Phase 4 models with versions)',
  (select count(*) from public.scientific_models where phase = 4) >= 21 and (select count(*) from public.model_versions v join public.scientific_models m on m.id = v.model_id where m.phase = 4) >= 21;
insert into _r select 'R13 real-data evaluations readable', (select count(*) from public.model_evaluations where real_data and experiment_id is not null) > 0;
insert into _r select 'R14 users cannot write the model catalogue', pg_temp.raises(
  $$insert into public.scientific_experiments (name, engine, status, real_data, started_at) values ('x', 'y', 'completed', true, now())$$, array['42501']);
with u as (update public.model_versions set status = 'validated_within_scope' returning 1) insert into _r select 'R15 users cannot promote model status', count(*) = 0 from u;
insert into _r select 'R16 org A sees only its own hazard events', (select count(*) from public.hazard_events where id in
  ('a4e00000-0000-4000-a000-0000000000a1', 'b4e00000-0000-4000-a000-0000000000b1')) = 1
  and (select count(*) from public.hazard_geometries where organisation_id = 'b4bbbbbb-0000-4000-a000-000000000002') = 0;
insert into _r select 'R17 users cannot insert hazard events (engines write)', pg_temp.raises(
  $$insert into public.hazard_events (organisation_id, hazard_type, hazard_kind, engine) values ('a4aaaaaa-0000-4000-a000-000000000001', 'flood', 'observed', 'x')$$, array['42501']);
insert into _r select 'R18 org B forecasts invisible to org A', (select count(*) from public.forecast_records where id = 'b4f00000-0000-4000-a000-0000000000b1') = 0;
insert into _r select 'R19 hazards_for_asset finds the intersecting flood for own asset',
  (select count(*) from public.hazards_for_asset('a4000000-0000-4000-a000-0000000000a1') where intersects) = 1;
insert into _r select 'R20 hazards_for_asset reveals nothing for another organisation''s asset',
  (select count(*) from public.hazards_for_asset('b4000000-0000-4000-a000-0000000000b1')) = 0;
insert into public.analysis_configurations (id, organisation_id, name, engine, config) values
  ('a4c00000-0000-4000-a000-0000000000a1', 'a4aaaaaa-0000-4000-a000-000000000001', 'Kerala floods AOI', 'flood_detection', '{"bbox": [76, 9, 77, 10]}');
insert into _r select 'R21 analyst saves a configuration', exists (select 1 from public.analysis_configurations where id = 'a4c00000-0000-4000-a000-0000000000a1');
insert into _r select 'R22 cannot save configuration as another user', pg_temp.raises(
  $$insert into public.analysis_configurations (organisation_id, name, engine, config, created_by) values
    ('a4aaaaaa-0000-4000-a000-000000000001', 'x', 'e', '{}', '81111111-1111-4111-8111-111111111111')$$, array['42501']);
insert into _r select 'R23 cannot move a configuration to another organisation', pg_temp.raises(
  $$update public.analysis_configurations set organisation_id = 'b4bbbbbb-0000-4000-a000-000000000002' where id = 'a4c00000-0000-4000-a000-0000000000a1'$$, array['42501']);

-- ---------------------------------------------------------------- viewer A
select pg_temp.act_as('83333333-3333-4333-8333-333333333333');
insert into _r select 'R24 viewer reads own organisation hazard events', (select count(*) from public.hazard_events where id = 'a4e00000-0000-4000-a000-0000000000a1') = 1;
insert into _r select 'R25 viewer cannot save configurations', pg_temp.raises(
  $$insert into public.analysis_configurations (organisation_id, name, engine, config) values ('a4aaaaaa-0000-4000-a000-000000000001', 'v', 'e', '{}')$$, array['42501']);

-- ---------------------------------------------------------------- admin B
select pg_temp.act_as('84444444-4444-4444-8444-444444444444');
insert into _r select 'R26 org B cannot see org A configurations or hazards',
  (select count(*) from public.analysis_configurations where id = 'a4c00000-0000-4000-a000-0000000000a1') = 0
  and (select count(*) from public.hazard_events where id = 'a4e00000-0000-4000-a000-0000000000a1') = 0;
with d as (delete from public.analysis_configurations where id = 'a4c00000-0000-4000-a000-0000000000a1' returning 1)
insert into _r select 'R27 org B cannot delete org A configuration', count(*) = 0 from d;
insert into _r select 'R28 org B sees its own forecast', (select count(*) from public.forecast_records where id = 'b4f00000-0000-4000-a000-0000000000b1') = 1;

-- ---------------------------------------------------------------- anonymous
reset role;
set local role anon;
insert into _r select 'R29 anonymous cannot read hazard events', pg_temp.raises($$select 1 from public.hazard_events$$, array['42501']);

reset role;
select test, case when passed then 'PASS' else 'FAIL' end as result from _r order by test;
do $$
declare n int; f int;
begin
  select count(*), count(*) filter (where not passed) into n, f from _r;
  if f > 0 then raise exception '% of % Phase 4 RLS tests FAILED', f, n; end if;
  raise notice '% of % Phase 4 RLS tests passed', n, n;
end $$;
rollback;
