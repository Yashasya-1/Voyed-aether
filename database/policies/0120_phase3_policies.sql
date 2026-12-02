-- =============================================================================
-- Voyed Aether — Phase 3 grants and row-level security. Idempotent.
-- Principle: users read and write only their organisation's assets (assets.read / assets.write);
-- computed records (exposure, monitoring executions, exceedances, alerts) are written by the service role only.
-- =============================================================================

-- ---------------------------------------------------------------- grants for new tables
grant select, insert, update, delete on public.asset_parameters, public.asset_groups, public.asset_group_members,
  public.orbital_element_sets, public.operational_thresholds, public.vulnerability_parameters, public.monitoring_configurations
  to authenticated;
grant select on public.exposure_records, public.monitoring_executions, public.threshold_exceedance_events, public.asset_audit_log
  to authenticated;
grant all on public.asset_parameters, public.asset_groups, public.asset_group_members, public.orbital_element_sets,
  public.operational_thresholds, public.vulnerability_parameters, public.monitoring_configurations, public.monitoring_executions,
  public.threshold_exceedance_events, public.exposure_records, public.asset_audit_log to service_role;
grant usage, select on sequence public.asset_audit_log_id_seq to service_role;
revoke all on public.asset_parameters, public.asset_groups, public.asset_group_members, public.orbital_element_sets,
  public.operational_thresholds, public.vulnerability_parameters, public.monitoring_configurations, public.monitoring_executions,
  public.threshold_exceedance_events, public.exposure_records, public.asset_audit_log from anon;
grant select on public.infrastructure_assets_v3 to authenticated;
revoke all on public.infrastructure_assets_v3 from anon;
grant execute on function public.assets_in_bbox(double precision, double precision, double precision, double precision) to authenticated;
revoke execute on function public.assets_in_bbox(double precision, double precision, double precision, double precision) from anon, public;

-- Column-level protection: users may not move an asset to another organisation or rewrite who created it.
revoke update on public.infrastructure_assets from authenticated;
grant update (name, asset_code, category, geometry, geometry_kind, location, boundary, elevation_m, criticality, description,
              status, archived_at, operational_status, construction_date, responsible_person, monitoring_priority, updated_by)
  on public.infrastructure_assets to authenticated;
-- Monitoring bookkeeping columns (last_*, next_due_at, status 'error') are maintained by the service role.
revoke insert, update on public.monitoring_configurations from authenticated;
grant insert (asset_id, organisation_id, variables, interval_minutes, sources, alert_preferences, priority, status, created_by, next_due_at)
  on public.monitoring_configurations to authenticated;
grant update (variables, interval_minutes, sources, alert_preferences, priority, status) on public.monitoring_configurations to authenticated;
-- Alerts: only the acknowledgement columns can be changed by users.
revoke update on public.alerts from authenticated;
grant update (acknowledged_at, acknowledged_by) on public.alerts to authenticated;

-- ---------------------------------------------------------------- RLS enable
alter table public.asset_parameters enable row level security;
alter table public.asset_groups enable row level security;
alter table public.asset_group_members enable row level security;
alter table public.orbital_element_sets enable row level security;
alter table public.exposure_records enable row level security;
alter table public.operational_thresholds enable row level security;
alter table public.vulnerability_parameters enable row level security;
alter table public.monitoring_configurations enable row level security;
alter table public.monitoring_executions enable row level security;
alter table public.threshold_exceedance_events enable row level security;
alter table public.asset_audit_log enable row level security;

-- ---------------------------------------------------------------- org-scoped read/write tables
do $$
declare t text;
begin
  foreach t in array array['asset_parameters', 'asset_groups', 'asset_group_members', 'orbital_element_sets',
                           'operational_thresholds', 'vulnerability_parameters', 'monitoring_configurations'] loop
    execute format('drop policy if exists %1$s_select on public.%1$I', t);
    execute format($p$create policy %1$s_select on public.%1$I for select to authenticated using (
      (select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()))$p$, t);
    execute format('drop policy if exists %1$s_write on public.%1$I', t);
    execute format($p$create policy %1$s_write on public.%1$I for all to authenticated using (
      (select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
      with check ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))$p$, t);
  end loop;
  -- computed / log tables: read-only for users
  foreach t in array array['exposure_records', 'monitoring_executions', 'threshold_exceedance_events', 'asset_audit_log'] loop
    execute format('drop policy if exists %1$s_select on public.%1$I', t);
    execute format($p$create policy %1$s_select on public.%1$I for select to authenticated using (
      (select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()))$p$, t);
  end loop;
end $$;

-- ---------------------------------------------------------------- alerts acknowledgement: must record the acting user
drop policy if exists alerts_acknowledge on public.alerts;
create policy alerts_acknowledge on public.alerts for update to authenticated
using ((select private.has_org_permission(organisation_id, 'alerts.manage')) or (select private.is_super_admin()))
with check (((select private.has_org_permission(organisation_id, 'alerts.manage')) or (select private.is_super_admin()))
            and (acknowledged_by is null or acknowledged_by = (select auth.uid())));

grant execute on function public.register_asset(jsonb, jsonb, jsonb, jsonb, jsonb, jsonb) to authenticated;
revoke execute on function public.register_asset(jsonb, jsonb, jsonb, jsonb, jsonb, jsonb) from anon, public;
