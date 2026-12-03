-- Phase 3 RLS / integrity tests (self-contained, rolled back).
\set ON_ERROR_STOP on
begin;
insert into auth.users (id, email) values
  ('71111111-1111-4111-8111-111111111111', 'p3.admin.a@test.local'),
  ('72222222-2222-4222-8222-222222222222', 'p3.analyst.a@test.local'),
  ('73333333-3333-4333-8333-333333333333', 'p3.viewer.a@test.local'),
  ('74444444-4444-4444-8444-444444444444', 'p3.admin.b@test.local'),
  ('75555555-5555-4555-8555-555555555555', 'p3.super@test.local');
update public.profiles set is_super_admin = true where id = '75555555-5555-4555-8555-555555555555';
insert into public.organisations (id, name, slug) values
  ('a3aaaaaa-0000-4000-a000-000000000001', 'P3 Org A', 'p3-org-a'), ('b3bbbbbb-0000-4000-a000-000000000002', 'P3 Org B', 'p3-org-b');
insert into public.organisation_memberships (organisation_id, user_id, role) values
  ('a3aaaaaa-0000-4000-a000-000000000001', '71111111-1111-4111-8111-111111111111', 'org_admin'),
  ('a3aaaaaa-0000-4000-a000-000000000001', '72222222-2222-4222-8222-222222222222', 'analyst'),
  ('a3aaaaaa-0000-4000-a000-000000000001', '73333333-3333-4333-8333-333333333333', 'viewer'),
  ('b3bbbbbb-0000-4000-a000-000000000002', '74444444-4444-4444-8444-444444444444', 'org_admin');
-- Org B private asset (created as service role)
insert into public.infrastructure_assets (id, organisation_id, name, category, geometry, created_by) values
  ('b3000000-0000-4000-a000-0000000000b1', 'b3bbbbbb-0000-4000-a000-000000000002', 'B private substation', 'electrical_substation',
   'SRID=4326;POINT(77.2 28.6)', '74444444-4444-4444-8444-444444444444');
insert into public.alerts (id, organisation_id, asset_id, severity, title, data_class, dedup_key) values
  ('b3a00000-0000-4000-a000-0000000000b1', 'b3bbbbbb-0000-4000-a000-000000000002', 'b3000000-0000-4000-a000-0000000000b1', 'warning', 'B alert', 'derived', 'B:k');

create temp table _r (test text, passed boolean);
grant all on _r to authenticated, anon;
create or replace function pg_temp.act_as(uid uuid) returns void language plpgsql as $$
begin execute 'reset role'; perform set_config('request.jwt.claim.sub', uid::text, true); execute 'set local role authenticated'; end $$;
create or replace function pg_temp.raises(sql text, codes text[]) returns boolean language plpgsql as $$
begin execute sql; return false;
exception when others then return sqlstate = any(codes); end $$;

-- ---------------------------------------------------------------- analyst A
select pg_temp.act_as('72222222-2222-4222-8222-222222222222');
insert into public.infrastructure_assets (id, organisation_id, name, category, geometry, created_by) values
  ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'A highway', 'highway',
   'SRID=4326;LINESTRING(75 26, 75.5 26)', '72222222-2222-4222-8222-222222222222');
insert into _r select 'Q01 analyst registers line asset; representative point + kind derived',
  count(*) = 1 and bool_and(geometry_kind = 'line' and abs(longitude - 75.25) < 0.26 and abs(latitude - 26) < 0.01)
  from public.infrastructure_assets_v3 where id = 'a3000000-0000-4000-a000-0000000000a1';
insert into _r select 'Q02 org A cannot see org B assets (table + view)',
  (select count(*) from public.infrastructure_assets where organisation_id = 'b3bbbbbb-0000-4000-a000-000000000002') = 0
  and (select count(*) from public.infrastructure_assets_v3 where id = 'b3000000-0000-4000-a000-0000000000b1') = 0;
insert into _r select 'Q03 cannot insert into org B', pg_temp.raises($$insert into public.infrastructure_assets (organisation_id, name, category, created_by)
  values ('b3bbbbbb-0000-4000-a000-000000000002', 'x', 'highway', '72222222-2222-4222-8222-222222222222')$$, array['42501']);
with u as (update public.infrastructure_assets set name = 'hacked' where id = 'b3000000-0000-4000-a000-0000000000b1' returning 1)
insert into _r select 'Q04 cannot update org B asset', count(*) = 0 from u;
insert into _r select 'Q05 cannot move own asset to another organisation', pg_temp.raises(
  $$update public.infrastructure_assets set organisation_id = 'b3bbbbbb-0000-4000-a000-000000000002' where id = 'a3000000-0000-4000-a000-0000000000a1'$$, array['42501']);
insert into _r select 'Q06 cannot attach parameter of org A to org B asset', pg_temp.raises(
  $$insert into public.asset_parameters (asset_id, organisation_id, section, key, value_num, unit, provenance)
    values ('b3000000-0000-4000-a000-0000000000b1', 'a3aaaaaa-0000-4000-a000-000000000001', 'engineering', 'voltage_kv', 400, 'kV', 'user_provided')$$,
  array['23514', '42501']);
insert into _r select 'Q07 unknown parameter cannot carry a value', pg_temp.raises(
  $$insert into public.asset_parameters (asset_id, organisation_id, section, key, value_num, provenance)
    values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'engineering', 'lanes', 4, 'unknown')$$, array['23514']);
insert into _r select 'Q08 manufacturer value requires a source reference', pg_temp.raises(
  $$insert into public.asset_parameters (asset_id, organisation_id, section, key, value_num, provenance)
    values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'engineering', 'lanes', 4, 'manufacturer_specification')$$, array['23514']);
insert into public.asset_parameters (asset_id, organisation_id, section, key, value_num, provenance, recorded_by)
  values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'engineering', 'lanes', 4, 'user_provided', '72222222-2222-4222-8222-222222222222');
insert into _r select 'Q09 threshold without source reference rejected', pg_temp.raises(
  $$insert into public.operational_thresholds (asset_id, organisation_id, name, variable, operator, limit_value, unit, source_type, source_reference)
    values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'T', 'air_temperature_2m', 'above', 45, 'degC', 'operator_defined', '')$$, array['23514']);
insert into public.operational_thresholds (id, asset_id, organisation_id, name, variable, operator, limit_value, unit, source_type, source_reference)
  values ('a3700000-0000-4000-a000-0000000000a1', 'a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'Road heat', 'air_temperature_2m', 'above', 45, 'degC', 'operator_defined', 'Ops manual (TEST)');
insert into _r select 'Q10 user cannot write exposure records', pg_temp.raises(
  $$insert into public.exposure_records (asset_id, organisation_id, engine, engine_version, mode, result)
    values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'x', '0', 'historical', '{}')$$, array['42501']);
insert into _r select 'Q11 user cannot create alerts', pg_temp.raises(
  $$insert into public.alerts (organisation_id, severity, title, data_class) values ('a3aaaaaa-0000-4000-a000-000000000001', 'info', 'x', 'derived')$$, array['42501']);
insert into _r select 'Q12 cannot write monitoring bookkeeping columns', pg_temp.raises(
  $$insert into public.monitoring_configurations (asset_id, organisation_id, last_success_at) values
    ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', now())$$, array['42501']);
insert into public.monitoring_configurations (asset_id, organisation_id, variables, interval_minutes)
  values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', '{air_temperature_2m}', 180);
update public.infrastructure_assets set criticality = 4 where id = 'a3000000-0000-4000-a000-0000000000a1';
insert into _r select 'Q13 audit log records insert + update diff', count(*) >= 2
  and bool_or(action = 'update' and changes ? 'criticality') from public.asset_audit_log where asset_id = 'a3000000-0000-4000-a000-0000000000a1';
insert into _r select 'Q14 bbox query returns only own assets', count(*) = 1 from public.assets_in_bbox(70, 20, 80, 30);
insert into _r select 'Q15 oversized bbox refused (limit 3600 deg² since v0.4.6)', pg_temp.raises($$select * from public.assets_in_bbox(0, 0, 80, 50)$$, array['22023']);

select public.register_asset('{"organisation_id": "a3aaaaaa-0000-4000-a000-000000000001", "name": "Ref solar farm (TEST)", "category": "solar_farm",
   "geometry_ewkt": "SRID=4326;POLYGON((71.9 27,72 27,72 27.1,71.9 27))"}'::jsonb,
  '[{"section": "engineering", "key": "capacity_mw_dc", "value_num": 50, "unit": "MW", "provenance": "user_provided"},
    {"section": "engineering", "key": "tilt_deg", "provenance": "unknown"}]'::jsonb, null, null,
  '[{"name": "Module ambient", "variable": "air_temperature_2m", "operator": "above", "limit_value": 45, "unit": "degC",
     "source_type": "research_assumption", "source_reference": "Demonstration threshold (TEST)"}]'::jsonb,
  '{"variables": ["air_temperature_2m"], "interval_minutes": 360}'::jsonb);
insert into _r select 'Q27 register_asset creates asset, parameters, threshold, monitoring atomically',
  (select count(*) from public.infrastructure_assets where name = 'Ref solar farm (TEST)') = 1
  and (select count(*) from public.asset_parameters p join public.infrastructure_assets a on a.id = p.asset_id where a.name = 'Ref solar farm (TEST)') = 2
  and (select count(*) from public.operational_thresholds where name = 'Module ambient') = 1
  and (select count(*) from public.monitoring_configurations m join public.infrastructure_assets a on a.id = m.asset_id where a.name = 'Ref solar farm (TEST)') = 1;
insert into _r select 'Q28 register_asset is atomic (bad parameter → no asset)', pg_temp.raises(
  $$select public.register_asset('{"organisation_id": "a3aaaaaa-0000-4000-a000-000000000001", "name": "Atomic (TEST)", "category": "solar_farm"}'::jsonb,
    '[{"section": "engineering", "key": "capacity_mw_dc", "value_num": 5, "provenance": "manufacturer_specification"}]'::jsonb)$$, array['23514'])
  and (select count(*) from public.infrastructure_assets where name = 'Atomic (TEST)') = 0;
insert into _r select 'Q29 register_asset cannot target another organisation', pg_temp.raises(
  $$select public.register_asset('{"organisation_id": "b3bbbbbb-0000-4000-a000-000000000002", "name": "Cross (TEST)", "category": "solar_farm"}'::jsonb)$$, array['42501']);

-- ---------------------------------------------------------------- service role creates computed records + alerts
reset role;
insert into public.exposure_records (asset_id, organisation_id, engine, engine_version, mode, result)
  values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'AETHER-EXP-E01', '0.1.0', 'current_forecast', '{"t":1}');
insert into public.alerts (id, organisation_id, asset_id, severity, title, data_class, dedup_key, classification)
  values ('a3a00000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'a3000000-0000-4000-a000-0000000000a1', 'warning', 'A alert', 'derived', 'A:t1:forecast', 'threshold_exceeded');
insert into _r select 'Q16 duplicate open alert blocked by dedup index', pg_temp.raises(
  $$insert into public.alerts (organisation_id, severity, title, data_class, dedup_key) values ('a3aaaaaa-0000-4000-a000-000000000001', 'warning', 'dup', 'derived', 'A:t1:forecast')$$, array['23505']);

-- ---------------------------------------------------------------- viewer A
select pg_temp.act_as('73333333-3333-4333-8333-333333333333');
insert into _r select 'Q17 viewer reads assets, exposure and audit of own org',
  (select count(*) from public.infrastructure_assets) = 2 and (select count(*) from public.exposure_records) = 1 and (select count(*) from public.asset_audit_log) >= 2;
insert into _r select 'Q18 viewer cannot add thresholds', pg_temp.raises(
  $$insert into public.operational_thresholds (asset_id, organisation_id, name, variable, operator, limit_value, unit, source_type, source_reference)
    values ('a3000000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'T', 'x', 'above', 1, 'u', 'operator_defined', 'r')$$, array['42501']);

-- ---------------------------------------------------------------- analyst cannot acknowledge (no alerts.manage)
select pg_temp.act_as('72222222-2222-4222-8222-222222222222');
with u as (update public.alerts set acknowledged_at = now(), acknowledged_by = '72222222-2222-4222-8222-222222222222' where id = 'a3a00000-0000-4000-a000-0000000000a1' returning 1)
insert into _r select 'Q19 analyst cannot acknowledge alerts', count(*) = 0 from u;

-- ---------------------------------------------------------------- admin A
select pg_temp.act_as('71111111-1111-4111-8111-111111111111');
insert into _r select 'Q20 admin cannot acknowledge in someone else''s name', pg_temp.raises(
  $$update public.alerts set acknowledged_at = now(), acknowledged_by = '72222222-2222-4222-8222-222222222222' where id = 'a3a00000-0000-4000-a000-0000000000a1'$$, array['42501']);
with u as (update public.alerts set acknowledged_at = now(), acknowledged_by = '71111111-1111-4111-8111-111111111111' where id = 'a3a00000-0000-4000-a000-0000000000a1' returning 1)
insert into _r select 'Q21 admin acknowledges own-org alert', count(*) = 1 from u;
insert into _r select 'Q22 alert title not editable by users', pg_temp.raises(
  $$update public.alerts set title = 'x' where id = 'a3a00000-0000-4000-a000-0000000000a1'$$, array['42501']);
with u as (update public.alerts set acknowledged_at = now(), acknowledged_by = '71111111-1111-4111-8111-111111111111' where id = 'b3a00000-0000-4000-a000-0000000000b1' returning 1)
insert into _r select 'Q23 cannot acknowledge org B alert', count(*) = 0 from u;
insert into public.asset_groups (id, organisation_id, name) values ('a3600000-0000-4000-a000-0000000000a1', 'a3aaaaaa-0000-4000-a000-000000000001', 'Corridor');
insert into _r select 'Q24 cannot add org B asset to own group', pg_temp.raises(
  $$insert into public.asset_group_members (group_id, asset_id, organisation_id)
    values ('a3600000-0000-4000-a000-0000000000a1', 'b3000000-0000-4000-a000-0000000000b1', 'a3aaaaaa-0000-4000-a000-000000000001')$$, array['23514', '42501']);

-- ---------------------------------------------------------------- org B admin
select pg_temp.act_as('74444444-4444-4444-8444-444444444444');
insert into _r select 'Q25 org B sees none of org A exposure, thresholds, audit, monitoring',
  (select count(*) from public.exposure_records) = 0 and (select count(*) from public.operational_thresholds) = 0
  and (select count(*) from public.asset_audit_log where organisation_id = 'a3aaaaaa-0000-4000-a000-000000000001') = 0
  and (select count(*) from public.monitoring_configurations) = 0 and (select count(*) from public.asset_parameters) = 0;

-- ---------------------------------------------------------------- super admin
select pg_temp.act_as('75555555-5555-4555-8555-555555555555');
insert into _r select 'Q26 super admin sees both organisations', count(distinct organisation_id) = 2 from public.infrastructure_assets
  where id in ('a3000000-0000-4000-a000-0000000000a1', 'b3000000-0000-4000-a000-0000000000b1');

reset role;
select test, case when passed then 'PASS' else 'FAIL' end as result from _r order by test;
do $$
declare n int; f int;
begin
  select count(*), count(*) filter (where not passed) into n, f from _r;
  if f > 0 then raise exception '% of % Phase 3 RLS tests FAILED', f, n; end if;
  raise notice '% of % Phase 3 RLS tests passed', n, n;
end $$;
rollback;
