-- =============================================================================
-- Voyed Aether — Row-level security policies (apply after all migrations)
--
-- Principles
--   * RLS is enabled on EVERY table in `public`. No table is readable by `anon`.
--   * Organisation-scoped rows are visible only to members of that organisation
--     (or a super administrator). Writes require a named permission from
--     public.role_permissions, evaluated by private.has_org_permission().
--   * Scientific reference data (observations, models, data sources) is
--     readable by any authenticated user and writable only by the service
--     role (the backend ingest pipeline), which bypasses RLS.
--   * Policies are idempotent: each is dropped and recreated.
-- =============================================================================

-- Explicit grants. Newer Supabase projects may not auto-grant Data API access to
-- new tables; without these, signed-in users cannot read anything. RLS below
-- still restricts every row.
grant usage on schema public to authenticated, service_role;
grant select, insert, update, delete on all tables in schema public to authenticated;
grant all on all tables in schema public to service_role;
grant usage, select on all sequences in schema public to authenticated, service_role;
grant execute on all functions in schema public to authenticated, service_role;
grant usage on schema private, extensions to authenticated, service_role;
grant execute on all functions in schema private to authenticated, service_role;
revoke execute on function public.claim_next_analysis_job(text) from authenticated, anon, public;
alter default privileges in schema public grant select, insert, update, delete on tables to authenticated;
alter default privileges in schema public grant all on tables to service_role;

-- Belt and braces: the anonymous role gets nothing in public.
revoke all on all tables in schema public from anon;
revoke all on all sequences in schema public from anon;
alter default privileges in schema public revoke all on tables from anon;

do $$
declare t text;
begin
  foreach t in array array[
    'profiles','organisations','organisation_memberships','role_permissions','asset_categories',
    'infrastructure_assets','asset_specifications','asset_vulnerabilities','asset_incidents',
    'satellite_profiles','data_sources','scientific_datasets','environmental_observations',
    'orbital_observations','environmental_events','forecasts','scientific_models','model_versions',
    'model_evaluations','analysis_jobs','analysis_results','risk_assessments','reports','alerts',
    'audit_logs','system_health']
  loop
    execute format('alter table public.%I enable row level security', t);
    -- FORCE is deliberately not used: SECURITY DEFINER helpers owned by the
    -- migration role must read memberships without re-entering these policies.
  end loop;
end $$;

-- ---------------------------------------------------------------- profiles
drop policy if exists profiles_select on public.profiles;
create policy profiles_select on public.profiles for select to authenticated
using (
  id = (select auth.uid())
  or (select private.is_super_admin())
  or exists (
    select 1 from public.organisation_memberships mine
    join public.organisation_memberships theirs on theirs.organisation_id = mine.organisation_id
    where mine.user_id = (select auth.uid()) and theirs.user_id = profiles.id
  )
);
drop policy if exists profiles_update_self on public.profiles;
create policy profiles_update_self on public.profiles for update to authenticated
using (id = (select auth.uid()) or (select private.is_super_admin()))
with check (id = (select auth.uid()) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- organisations
drop policy if exists organisations_select on public.organisations;
create policy organisations_select on public.organisations for select to authenticated
using ((select private.is_org_member(id)) or (select private.is_super_admin()));
drop policy if exists organisations_super_admin_write on public.organisations;
create policy organisations_super_admin_write on public.organisations for all to authenticated
using ((select private.is_super_admin())) with check ((select private.is_super_admin()));

-- ---------------------------------------------------------------- memberships
drop policy if exists memberships_select on public.organisation_memberships;
create policy memberships_select on public.organisation_memberships for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));
drop policy if exists memberships_manage on public.organisation_memberships;
create policy memberships_manage on public.organisation_memberships for all to authenticated
using ((select private.has_org_permission(organisation_id, 'members.manage')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'members.manage')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- catalogues
drop policy if exists role_permissions_read on public.role_permissions;
create policy role_permissions_read on public.role_permissions for select to authenticated using (true);
drop policy if exists asset_categories_read on public.asset_categories;
create policy asset_categories_read on public.asset_categories for select to authenticated using (true);

-- ---------------------------------------------------------------- assets
drop policy if exists assets_select on public.infrastructure_assets;
create policy assets_select on public.infrastructure_assets for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));
drop policy if exists assets_insert on public.infrastructure_assets;
create policy assets_insert on public.infrastructure_assets for insert to authenticated
with check (
  ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
  and created_by = (select auth.uid())
);
drop policy if exists assets_update on public.infrastructure_assets;
create policy assets_update on public.infrastructure_assets for update to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()));
-- Assets are archived, not deleted; only super admins may hard-delete.
drop policy if exists assets_delete on public.infrastructure_assets;
create policy assets_delete on public.infrastructure_assets for delete to authenticated
using ((select private.is_super_admin()));

-- Child tables inherit access from their parent asset.
do $$
declare t text;
begin
  foreach t in array array['asset_specifications','asset_vulnerabilities','asset_incidents'] loop
    execute format('drop policy if exists %1$s_select on public.%1$I', t);
    execute format($p$create policy %1$s_select on public.%1$I for select to authenticated using (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.read')) or (select private.is_super_admin()))))$p$, t);
    execute format('drop policy if exists %1$s_write on public.%1$I', t);
    execute format($p$create policy %1$s_write on public.%1$I for all to authenticated using (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.write')) or (select private.is_super_admin()))))
      with check (
      exists (select 1 from public.infrastructure_assets a where a.id = asset_id
              and ((select private.has_org_permission(a.organisation_id, 'assets.write')) or (select private.is_super_admin()))))$p$, t);
  end loop;
end $$;

drop policy if exists satellite_profiles_select on public.satellite_profiles;
create policy satellite_profiles_select on public.satellite_profiles for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));
drop policy if exists satellite_profiles_write on public.satellite_profiles;
create policy satellite_profiles_write on public.satellite_profiles for all to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()))
with check ((select private.has_org_permission(organisation_id, 'assets.write')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- shared scientific reference data
do $$
declare t text;
begin
  foreach t in array array['data_sources','scientific_datasets','environmental_observations',
    'orbital_observations','environmental_events','forecasts','scientific_models','model_versions','model_evaluations'] loop
    execute format('drop policy if exists %1$s_read on public.%1$I', t);
    execute format('create policy %1$s_read on public.%1$I for select to authenticated using (true)', t);
    -- No insert/update/delete policies: only the service role (bypasses RLS) writes.
  end loop;
end $$;

-- ---------------------------------------------------------------- analysis jobs & results
drop policy if exists analysis_jobs_select on public.analysis_jobs;
create policy analysis_jobs_select on public.analysis_jobs for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));
drop policy if exists analysis_jobs_insert on public.analysis_jobs;
create policy analysis_jobs_insert on public.analysis_jobs for insert to authenticated
with check (
  (select private.has_org_permission(organisation_id, 'analyses.run'))
  and user_id = (select auth.uid())
  and status = 'queued' and started_at is null and finished_at is null and worker_id is null
);
-- No UPDATE/DELETE policy: status transitions are made by the worker (service role)
-- or by public.cancel_analysis_job().

drop policy if exists analysis_results_select on public.analysis_results;
create policy analysis_results_select on public.analysis_results for select to authenticated
using ((select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

drop policy if exists risk_assessments_select on public.risk_assessments;
create policy risk_assessments_select on public.risk_assessments for select to authenticated
using ((select private.has_org_permission(organisation_id, 'assets.read')) or (select private.is_super_admin()));

-- ---------------------------------------------------------------- reports & alerts
drop policy if exists reports_select on public.reports;
create policy reports_select on public.reports for select to authenticated
using ((select private.has_org_permission(organisation_id, 'reports.read')) or (select private.is_super_admin()));
drop policy if exists reports_insert on public.reports;
create policy reports_insert on public.reports for insert to authenticated
with check ((select private.has_org_permission(organisation_id, 'reports.write')) and created_by = (select auth.uid()));

drop policy if exists alerts_select on public.alerts;
create policy alerts_select on public.alerts for select to authenticated
using ((select private.has_org_permission(organisation_id, 'alerts.read')) or (select private.is_super_admin()));
drop policy if exists alerts_acknowledge on public.alerts;
create policy alerts_acknowledge on public.alerts for update to authenticated
using ((select private.has_org_permission(organisation_id, 'alerts.manage')))
with check ((select private.has_org_permission(organisation_id, 'alerts.manage')));

-- ---------------------------------------------------------------- audit & health
drop policy if exists audit_logs_select on public.audit_logs;
create policy audit_logs_select on public.audit_logs for select to authenticated
using ((select private.is_super_admin())
       or (organisation_id is not null and (select private.has_org_permission(organisation_id, 'audit.read'))));

drop policy if exists system_health_select on public.system_health;
create policy system_health_select on public.system_health for select to authenticated
using ((select private.is_super_admin()));

-- ---------------------------------------------------------------- storage (Supabase only)
-- Reports bucket: objects are stored under '<organisation_id>/<report_id>.pdf'.
do $$
begin
  if exists (select 1 from information_schema.schemata where schema_name = 'storage')
     and exists (select 1 from information_schema.tables where table_schema = 'storage' and table_name = 'buckets') then
    insert into storage.buckets (id, name, public) values ('reports', 'reports', false) on conflict (id) do nothing;
    execute 'drop policy if exists reports_bucket_read on storage.objects';
    execute $p$create policy reports_bucket_read on storage.objects for select to authenticated using (
      bucket_id = 'reports' and (select private.has_org_permission(((storage.foldername(name))[1])::uuid, 'reports.read')))$p$;
    execute 'drop policy if exists reports_bucket_write on storage.objects';
    execute $p$create policy reports_bucket_write on storage.objects for insert to authenticated with check (
      bucket_id = 'reports' and (select private.has_org_permission(((storage.foldername(name))[1])::uuid, 'reports.write')))$p$;
  end if;
end $$;
