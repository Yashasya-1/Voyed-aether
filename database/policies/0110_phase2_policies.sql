-- =============================================================================
-- Voyed Aether — Phase 2 row-level security (applied after 0100)
-- =============================================================================

grant select, insert, update, delete on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue,
  public.environmental_detections, public.data_retention_policies to authenticated;
grant all on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue, public.environmental_detections,
  public.data_retention_policies to service_role;
revoke all on public.ingestion_runs, public.data_quality_reports, public.satellite_catalogue, public.environmental_detections,
  public.data_retention_policies from anon;

do $$
declare t text;
begin
  foreach t in array array['ingestion_runs','data_quality_reports','satellite_catalogue','environmental_detections','data_retention_policies'] loop
    execute format('alter table public.%I enable row level security', t);
  end loop;
end $$;

-- Operations data: super administrators only (writes by the API's service role).
drop policy if exists ingestion_runs_select on public.ingestion_runs;
create policy ingestion_runs_select on public.ingestion_runs for select to authenticated using ((select private.is_super_admin()));
drop policy if exists data_quality_reports_select on public.data_quality_reports;
create policy data_quality_reports_select on public.data_quality_reports for select to authenticated using ((select private.is_super_admin()));
drop policy if exists retention_select on public.data_retention_policies;
create policy retention_select on public.data_retention_policies for select to authenticated using ((select private.is_super_admin()));
drop policy if exists retention_write on public.data_retention_policies;
create policy retention_write on public.data_retention_policies for all to authenticated
  using ((select private.is_super_admin())) with check ((select private.is_super_admin()));

-- Public orbital metadata: readable by any signed-in user.
drop policy if exists satellite_catalogue_read on public.satellite_catalogue;
create policy satellite_catalogue_read on public.satellite_catalogue for select to authenticated using (true);

-- Detections: platform-wide rows (organisation_id is null) visible to all signed-in users;
-- organisation rows only to members. No user writes (engines write via service role).
drop policy if exists environmental_detections_select on public.environmental_detections;
create policy environmental_detections_select on public.environmental_detections for select to authenticated
using (organisation_id is null or (select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

-- Datasets: replace the Phase 1 "everyone reads everything" policy now that datasets can be organisation-private.
drop policy if exists scientific_datasets_read on public.scientific_datasets;
create policy scientific_datasets_read on public.scientific_datasets for select to authenticated
using (organisation_id is null or (select private.is_org_member(organisation_id)) or (select private.is_super_admin()));

-- Saved analyses: members may rename/save their organisation's jobs, but only those two columns.
revoke update on public.analysis_jobs from authenticated;
grant update (title, saved) on public.analysis_jobs to authenticated;
drop policy if exists analysis_jobs_save on public.analysis_jobs;
create policy analysis_jobs_save on public.analysis_jobs for update to authenticated
using ((select private.has_org_permission(organisation_id, 'analyses.run')))
with check ((select private.has_org_permission(organisation_id, 'analyses.run')));

-- Raster object storage (Supabase only): '<organisation_id>/<job_id>/<file>' or 'platform/<…>'.
do $$
begin
  if exists (select 1 from information_schema.tables where table_schema = 'storage' and table_name = 'buckets') then
    insert into storage.buckets (id, name, public, file_size_limit) values ('scientific-rasters', 'scientific-rasters', false, 52428800)
      on conflict (id) do nothing;
    execute 'drop policy if exists rasters_read on storage.objects';
    execute $p$create policy rasters_read on storage.objects for select to authenticated using (
      bucket_id = 'scientific-rasters' and (
        (storage.foldername(name))[1] = 'platform'
        or (select private.is_org_member(((storage.foldername(name))[1])::uuid))))$p$;
  end if;
end $$;
