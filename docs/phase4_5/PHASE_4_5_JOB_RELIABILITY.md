# Phase 4.5 — Background Job Reliability

## Design

| Element | Implementation |
|---|---|
| Queue | `analysis_jobs` with `attempts`, `max_attempts` (≤ 2 for users), `lease_expires_at`, `heartbeat_at`, `checkpoint` |
| Claim | `claim_analysis_jobs(worker, n, lease_s)`: `FOR UPDATE SKIP LOCKED`, oldest first |
| Liveness | `heartbeat_analysis_job` every 20 s extends the 90 s lease, records the stage, and detects cancellation or lost ownership |
| Recovery | `recover_expired_analysis_jobs` every 60 s: requeue while `attempts < max_attempts`; otherwise fail explicitly with `Interrupted` and no partial result |
| De-duplication | Generated `dedupe_key` (user, type, parameters) + partial unique index over active jobs; the API answers 409 with the existing job id |
| Idempotency | Before attempt > 1, outputs a previous attempt may have written are deleted; results are written once, at completion |
| Memory guard | The worker stops claiming above 380 MB RSS (Render free: 512 MB) |
| Privileges | Worker functions are revoked from `authenticated`, `anon` and `public`; only the service role calls them |
| Fallback | If the database lacks the functions, the API runs legacy in-process mode and reports `jobs.mode = "legacy"` |
| UI | Job states queued / running / retrying / interrupted / failed / completed, each with a plain explanation (`components/system/states.tsx`) |

## Demonstration J — interruption recovery

| Scenario | Test | Result |
|---|---|---|
| Lease expires mid-run, retries left → requeued, then completes | RLS J09; API `test_interrupted_job_is_retried_then_completes` | pass |
| Lease expires on the last attempt → explicit failure, no partial result | J10; `test_interrupted_job_without_retries_fails_explicitly` | pass |
| Two workers claim concurrently → never the same job | J07 | pass |
| User cancels → worker sees it at the next heartbeat | J12; `test_cancellation_reaches_the_worker_through_the_heartbeat` | pass |
| Duplicate submission → 409 with the existing id | J01; `test_duplicate_active_analysis_is_refused_with_existing_id` | pass |
| Users cannot claim, heartbeat or recover jobs, or alter lease columns | J02–J04 | pass |

## Honest limits

* The worker runs **inside the API process**. Jobs execute only while that process runs. On the Render free instance, queued jobs wait while it sleeps, and nothing keeps it awake.
* This is not continuous monitoring. Scheduled monitoring needs an external scheduler calling the monitoring endpoint.
* Production has not yet been upgraded to this schema, so it still runs in legacy mode until the upgrade SQL is applied.
