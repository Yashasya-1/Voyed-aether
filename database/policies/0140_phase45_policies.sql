-- Phase 4.5 policies. Idempotent.
-- schema_migrations: super administrators may read; nobody writes through the API.
drop policy if exists schema_migrations_read on public.schema_migrations;
create policy schema_migrations_read on public.schema_migrations for select to authenticated using ((select private.is_super_admin()));
revoke insert, update, delete on public.schema_migrations from anon, authenticated;
grant select on public.schema_migrations to authenticated;

-- Promotion decisions and deployments are public scientific metadata for signed-in users; writes only through
-- activate_model / rollback_model (security definer, super administrator) or the service role.
drop policy if exists model_promotion_decisions_read on public.model_promotion_decisions;
create policy model_promotion_decisions_read on public.model_promotion_decisions for select to authenticated using (true);
drop policy if exists model_deployments_read on public.model_deployments;
create policy model_deployments_read on public.model_deployments for select to authenticated using (true);
revoke insert, update, delete on public.model_promotion_decisions, public.model_deployments from anon, authenticated;
grant select on public.model_promotion_decisions, public.model_deployments to authenticated;

-- Job submission: Phase 1 rule plus the Phase 4.5 lease columns — a user cannot submit a job that looks claimed,
-- pre-consumes retries or raises its own retry budget above the default (lease columns are written only by the
-- service role; users can still update only title/saved, see 0110).
drop policy if exists analysis_jobs_insert on public.analysis_jobs;
create policy analysis_jobs_insert on public.analysis_jobs for insert to authenticated
with check (
  (select private.has_org_permission(organisation_id, 'analyses.run'))
  and user_id = (select auth.uid())
  and status = 'queued' and started_at is null and finished_at is null and worker_id is null
  and attempts = 0 and max_attempts <= 2 and lease_expires_at is null and heartbeat_at is null and checkpoint = '{}'::jsonb
);

-- Worker-only queue functions (0100 grants execute on ALL public functions to authenticated; revoke these explicitly).
revoke execute on function public.claim_analysis_jobs(text, integer, integer, text[]) from authenticated, anon, public;
revoke execute on function public.heartbeat_analysis_job(uuid, text, integer, jsonb) from authenticated, anon, public;
revoke execute on function public.recover_expired_analysis_jobs(text[]) from authenticated, anon, public;
grant execute on function public.claim_analysis_jobs(text, integer, integer, text[]), public.heartbeat_analysis_job(uuid, text, integer, jsonb),
  public.recover_expired_analysis_jobs(text[]) to service_role;
revoke execute on function public.aether_schema_report() from anon, public;
revoke execute on function public.activate_model(text, text, text, text), public.rollback_model(text, text) from anon, public;
