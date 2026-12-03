-- Phase 4.5 — durable analysis jobs (leases, heartbeats, recovery, de-duplication), controlled model deployment with
-- rollback, model input schemas, and a schema status report. Idempotent: safe to re-run.

-- ---------------------------------------------------------------- schema status (answers "has upgrade X been applied?")
create table if not exists public.schema_migrations (
  version     text primary key,
  applied_at  timestamptz not null default now(),
  note        text
);
alter table public.schema_migrations enable row level security;

create or replace function public.aether_schema_report()
returns jsonb language sql stable security invoker set search_path = '' as $$
  select jsonb_build_object(
    'phase1_core',         to_regclass('public.organisations') is not null and to_regclass('public.infrastructure_assets') is not null,
    'phase2_science',      to_regclass('public.scientific_datasets') is not null and to_regclass('public.environmental_detections') is not null,
    'phase3_infrastructure', to_regclass('public.monitoring_configurations') is not null and to_regclass('public.asset_parameters') is not null,
    'phase4_earth_ai',     to_regclass('public.hazard_events') is not null and to_regclass('public.forecast_records') is not null,
    'phase4_model_catalogue_rows', (select count(*) from public.scientific_models where phase = 4),
    'phase45_reliability', to_regclass('public.model_deployments') is not null,
    'recorded_migrations', coalesce((select jsonb_agg(version order by version) from public.schema_migrations), '[]'::jsonb));
$$;
revoke all on function public.aether_schema_report() from public, anon;
grant execute on function public.aether_schema_report() to authenticated, service_role;

-- ---------------------------------------------------------------- durable jobs
alter table public.analysis_jobs add column if not exists attempts integer not null default 0;
alter table public.analysis_jobs add column if not exists max_attempts integer not null default 2;
alter table public.analysis_jobs add column if not exists lease_expires_at timestamptz;
alter table public.analysis_jobs add column if not exists heartbeat_at timestamptz;
alter table public.analysis_jobs add column if not exists checkpoint jsonb not null default '{}'::jsonb;
alter table public.analysis_jobs add column if not exists dedupe_key text
  generated always as (md5(job_type || ':' || input_parameters::text)) stored;
do $$ begin
  if not exists (select 1 from pg_constraint where conname = 'analysis_jobs_attempts_ck') then
    alter table public.analysis_jobs add constraint analysis_jobs_attempts_ck check (max_attempts between 1 and 5 and attempts >= 0);
  end if;
end $$;
-- one identical active analysis per user (same type and parameters) — the API answers 409 with the existing job
create unique index if not exists analysis_jobs_active_dedupe_uix on public.analysis_jobs (user_id, dedupe_key)
  where status in ('queued', 'processing');
create index if not exists analysis_jobs_lease_idx on public.analysis_jobs (lease_expires_at) where status = 'processing';

-- Atomically claim up to max_jobs queued jobs of the given types (FOR UPDATE SKIP LOCKED: concurrent workers never
-- take the same job). Service role only.
create or replace function public.claim_analysis_jobs(worker text, lease_seconds integer, max_jobs integer, types text[])
returns setof public.analysis_jobs language plpgsql security definer set search_path = '' as $$
begin
  if lease_seconds not between 10 and 3600 or max_jobs not between 1 and 20 then
    raise exception 'invalid lease or batch size' using errcode = '22023';
  end if;
  return query
  update public.analysis_jobs j
     set status = 'processing', worker_id = worker, attempts = j.attempts + 1, started_at = coalesce(j.started_at, now()),
         lease_expires_at = now() + make_interval(secs => lease_seconds), heartbeat_at = now()
   where j.id in (select q.id from public.analysis_jobs q
                   where q.status = 'queued' and q.job_type = any(types) and q.attempts < q.max_attempts
                   order by q.queued_at for update skip locked limit max_jobs)
  returning j.*;
end $$;
revoke all on function public.claim_analysis_jobs(text, integer, integer, text[]) from public, anon, authenticated;
grant execute on function public.claim_analysis_jobs(text, integer, integer, text[]) to service_role;

-- Extend the lease of a job this worker owns; returns the job's current status so the worker notices cancellation
-- ('cancelled') or loss of ownership ('lost'). Optionally records a checkpoint (stage name, progress).
create or replace function public.heartbeat_analysis_job(job uuid, worker text, lease_seconds integer, stage jsonb default null)
returns text language plpgsql security definer set search_path = '' as $$
declare st public.job_status; w text;
begin
  update public.analysis_jobs
     set lease_expires_at = now() + make_interval(secs => lease_seconds), heartbeat_at = now(),
         checkpoint = coalesce(stage, checkpoint),
         progress = coalesce((stage ->> 'progress')::double precision, progress)
   where id = job and worker_id = worker and status = 'processing';
  select status, worker_id into st, w from public.analysis_jobs where id = job;
  if st is null then return 'missing'; end if;
  if st = 'processing' and w is distinct from worker then return 'lost'; end if;
  return st::text;
end $$;
revoke all on function public.heartbeat_analysis_job(uuid, text, integer, jsonb) from public, anon, authenticated;
grant execute on function public.heartbeat_analysis_job(uuid, text, integer, jsonb) to service_role;

-- Recover jobs whose lease expired (worker process stopped: host restart, free-tier spin-down, crash).
-- Retries remain → back to 'queued' (re-run from the start; results are written only at completion, idempotently).
-- No retries left → 'failed' with an explicit interruption error. Jobs from before Phase 4.5 (no lease) count as
-- expired 10 minutes after they started.
create or replace function public.recover_expired_analysis_jobs(types text[])
returns jsonb language plpgsql security definer set search_path = '' as $$
declare rq int; fl int;
begin
  with x as (
    update public.analysis_jobs
       set status = 'queued', worker_id = null, lease_expires_at = null,
           checkpoint = checkpoint || jsonb_build_object('recovered_at', now(), 'previous_attempt', attempts)
     where status = 'processing' and job_type = any(types) and attempts < max_attempts
       and coalesce(lease_expires_at, started_at + interval '10 minutes') < now()
    returning 1) select count(*) into rq from x;
  with y as (
    update public.analysis_jobs
       set status = 'failed', finished_at = now(), lease_expires_at = null,
           error = jsonb_build_object('type', 'Interrupted', 'message',
             'The analysis was interrupted (the API process stopped or restarted) and the retry limit was reached. No partial result was stored.')
     where status = 'processing' and job_type = any(types) and attempts >= max_attempts
       and coalesce(lease_expires_at, started_at + interval '10 minutes') < now()
    returning 1) select count(*) into fl from y;
  return jsonb_build_object('requeued', rq, 'failed', fl);
end $$;
revoke all on function public.recover_expired_analysis_jobs(text[]) from public, anon, authenticated;
grant execute on function public.recover_expired_analysis_jobs(text[]) to service_role;

-- ---------------------------------------------------------------- model input schema + promotion + deployment
alter table public.model_versions add column if not exists input_schema jsonb not null default '{}'::jsonb;

create table if not exists public.model_promotion_decisions (
  id              uuid primary key default extensions.gen_random_uuid(),
  model_id        text not null references public.scientific_models (id) on delete cascade,
  version         text not null,
  decision        text not null check (decision in ('promoted', 'rejected')),
  criteria        jsonb not null,                -- per-criterion pass/fail with evidence (pre-registered rule)
  evidence        text[] not null default '{}',  -- experiment run paths
  rule            text not null,                 -- path of the pre-registered criteria document
  decided_at      timestamptz not null default now(),
  decided_by      uuid references public.profiles (id),
  unique (model_id, version, decided_at),
  check (decision = 'rejected' or (criteria ->> 'all_pass') = 'true')
);
alter table public.model_promotion_decisions enable row level security;

create table if not exists public.model_deployments (
  id               uuid primary key default extensions.gen_random_uuid(),
  engine           text not null,
  model_id         text not null references public.scientific_models (id),
  version          text not null,
  active           boolean not null default true,
  reason           text not null,
  decision_id      uuid references public.model_promotion_decisions (id),
  activated_at     timestamptz not null default clock_timestamp(),
  activated_by     uuid references public.profiles (id),
  deactivated_at   timestamptz,
  deactivated_by   uuid references public.profiles (id)
);
create unique index if not exists model_deployments_one_active_uix on public.model_deployments (engine) where active;
alter table public.model_deployments enable row level security;

create or replace function public.activate_model(eng text, mid text, ver text, why text)
returns public.model_deployments language plpgsql security definer set search_path = '' as $$
declare d public.model_promotion_decisions; r public.model_deployments;
begin
  if not private.is_super_admin() then raise exception 'only a super administrator can activate models' using errcode = '42501'; end if;
  if coalesce(length(trim(why)), 0) < 10 then raise exception 'a reason (≥ 10 characters) is required' using errcode = '22023'; end if;
  select * into d from public.model_promotion_decisions where model_id = mid and version = ver and decision = 'promoted'
   order by decided_at desc limit 1;
  if d.id is null then
    raise exception 'model %@% has no passing promotion decision; it cannot be activated', mid, ver using errcode = '42501';
  end if;
  update public.model_deployments set active = false, deactivated_at = clock_timestamp(), deactivated_by = (select auth.uid())
   where engine = eng and active;
  insert into public.model_deployments (engine, model_id, version, reason, decision_id, activated_by)
  values (eng, mid, ver, why, d.id, (select auth.uid())) returning * into r;
  insert into public.audit_logs (actor_id, action, target_table, target_id, details)
  values ((select auth.uid()), 'model.activate', 'model_deployments', r.id::text, jsonb_build_object('engine', eng, 'model', mid, 'version', ver, 'reason', why));
  return r;
end $$;

-- Rollback: deactivate the current model; reactivate the previously active one if there was one, otherwise the engine
-- returns to its built-in baseline.
create or replace function public.rollback_model(eng text, why text)
returns jsonb language plpgsql security definer set search_path = '' as $$
declare cur public.model_deployments; prev public.model_deployments;
begin
  if not private.is_super_admin() then raise exception 'only a super administrator can roll back models' using errcode = '42501'; end if;
  select * into cur from public.model_deployments where engine = eng and active;
  if cur.id is null then raise exception 'no active model for %', eng using errcode = '22023'; end if;
  update public.model_deployments set active = false, deactivated_at = clock_timestamp(), deactivated_by = (select auth.uid()) where id = cur.id;
  select * into prev from public.model_deployments where engine = eng and id <> cur.id and deactivated_at is not null
   and activated_at < cur.activated_at order by activated_at desc limit 1;
  if prev.id is not null then
    insert into public.model_deployments (engine, model_id, version, reason, decision_id, activated_by)
    values (eng, prev.model_id, prev.version, 'rollback: ' || why, prev.decision_id, (select auth.uid()));
  end if;
  insert into public.audit_logs (actor_id, action, target_table, target_id, details)
  values ((select auth.uid()), 'model.rollback', 'model_deployments', cur.id::text,
          jsonb_build_object('engine', eng, 'from', cur.model_id || '@' || cur.version,
                             'to', coalesce(prev.model_id || '@' || prev.version, 'built-in baseline'), 'reason', why));
  return jsonb_build_object('deactivated', cur.model_id || '@' || cur.version, 'now_active', coalesce(prev.model_id || '@' || prev.version, 'built-in baseline'));
end $$;
revoke all on function public.activate_model(text, text, text, text), public.rollback_model(text, text) from public, anon;
grant execute on function public.activate_model(text, text, text, text), public.rollback_model(text, text) to authenticated;

insert into public.schema_migrations (version, note) values ('0008_phase45_reliability', 'durable jobs, model deployment, schema report')
on conflict (version) do nothing;
