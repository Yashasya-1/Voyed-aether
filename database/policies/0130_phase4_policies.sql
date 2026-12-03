-- =============================================================================
-- Voyed Aether — Phase 4 row-level security (idempotent)
-- =============================================================================

-- ---------------------------------------------------------------- global research catalogue: read-only for users
grant select on public.model_artefacts, public.training_datasets, public.dataset_versions, public.scientific_experiments,
  public.validation_reports to authenticated;
grant all on public.model_artefacts, public.training_datasets, public.dataset_versions, public.scientific_experiments,
  public.validation_reports to service_role;
revoke all on public.model_artefacts, public.training_datasets, public.dataset_versions, public.scientific_experiments,
  public.validation_reports from anon;
do $$
declare t text;
begin
  foreach t in array array['model_artefacts', 'training_datasets', 'dataset_versions', 'scientific_experiments', 'validation_reports'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists %1$s_read on public.%1$I', t);
    execute format('create policy %1$s_read on public.%1$I for select to authenticated using (true)', t);
  end loop;
end $$;

-- ---------------------------------------------------------------- organisation results: members read; only the service role writes
grant select on public.hazard_events, public.hazard_geometries, public.forecast_records, public.forecast_uncertainty,
  public.environmental_predictions, public.infrastructure_exposure_predictions to authenticated;
grant all on public.hazard_events, public.hazard_geometries, public.forecast_records, public.forecast_uncertainty,
  public.environmental_predictions, public.infrastructure_exposure_predictions, public.analysis_configurations to service_role;
revoke all on public.hazard_events, public.hazard_geometries, public.forecast_records, public.forecast_uncertainty,
  public.environmental_predictions, public.infrastructure_exposure_predictions, public.analysis_configurations from anon;
do $$
declare t text;
begin
  foreach t in array array['hazard_events', 'hazard_geometries', 'forecast_records', 'forecast_uncertainty', 'environmental_predictions',
                           'infrastructure_exposure_predictions'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('drop policy if exists %1$s_select on public.%1$I', t);
    execute format('create policy %1$s_select on public.%1$I for select to authenticated using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()))', t);
  end loop;
end $$;

-- ---------------------------------------------------------------- saved analysis configurations: analysts/admins write
grant select, insert, delete on public.analysis_configurations to authenticated;
grant update (name, config, updated_at) on public.analysis_configurations to authenticated;
alter table public.analysis_configurations enable row level security;
drop policy if exists analysis_configurations_select on public.analysis_configurations;
create policy analysis_configurations_select on public.analysis_configurations for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));
drop policy if exists analysis_configurations_insert on public.analysis_configurations;
create policy analysis_configurations_insert on public.analysis_configurations for insert to authenticated
with check ((select private.has_org_permission(organisation_id, 'analyses.run')) and created_by = (select auth.uid()));
drop policy if exists analysis_configurations_update on public.analysis_configurations;
create policy analysis_configurations_update on public.analysis_configurations for update to authenticated
using ((select private.has_org_permission(organisation_id, 'analyses.run')))
with check ((select private.has_org_permission(organisation_id, 'analyses.run')));
drop policy if exists analysis_configurations_delete on public.analysis_configurations;
create policy analysis_configurations_delete on public.analysis_configurations for delete to authenticated
using ((select private.has_org_permission(organisation_id, 'analyses.run')));

revoke execute on function public.hazards_for_asset(uuid, timestamptz) from public, anon;
grant execute on function public.hazards_for_asset(uuid, timestamptz) to authenticated, service_role;
