# Phase 3 — Infrastructure Monitoring Architecture

## 1. Components

```
monitoring_configurations (per asset: variables, interval, sources, alert preferences, priority, status,
                           last_evaluated_at, last_success_at, next_due_at, last_error)
        │  manual: POST /v1/infrastructure/assets/{id}/monitoring/run         (analyst / org admin)
        │  scheduled: POST /v1/infrastructure/monitoring/run-due              (shared secret, server-to-server only)
        ▼
infra_service.run_monitoring
   1. monitoring_executions row (status=running)                    ← recorded before any work
   2. AETHER-EXP-E01 exposure (past 24 h + 3-day forecast)
   3. AETHER-THR-001 evaluation (observed part: data ≤ 3 h old, else insufficient information)
   4. threshold_exceedance_events (exceeded and approaching results)
   5. alerts — deduplicated, cooldown (below)
   6. exposure_records (compact form)
   7. execution → completed (overall class, counts) | failed (error text); configuration bookkeeping and next_due_at
```

## 2. Alerts: deduplication and cooldown

- **Dedup key.** `asset : sorted threshold ids : data part : class`. A partial unique index allows at most **one open alert per key per organisation** (`alerts_open_dedup_uq`, RLS test Q16).
- **Repeat of an open alert.** `occurrences += 1` and `last_seen_at` is updated. No new alert is created.
- **After acknowledgement.** The same condition is **suppressed** for `cooldown_minutes` (default 360). After that a new alert can be raised.
- **Alert level.** `min_class` per asset: exceeded only (default), or approaching and exceeded.
- **Acknowledgement.** Needs `alerts.manage` (org admin). The acting user is recorded and nobody can acknowledge in another user's name (RLS Q20). Users cannot create alerts or edit their text (Q11, Q22).

Verified by `test_monitoring_alert_dedup_ack_cooldown`: run 1 creates an alert, run 2 updates it (×2), acknowledgement is accepted, run 3 is suppressed.

## 3. Scheduling on free hosting

There is **no background scheduler** on the free stack: Render Free sleeps and Vercel Hobby has no long-running jobs. Phase 3 therefore offers:

- **On-demand and manual runs** from the UI or API. These always work.
- **Scheduled runs**, available only if an *external* scheduler calls `POST /v1/infrastructure/monitoring/run-due` with the header `X-Aether-Cron-Secret: $MONITORING_CRON_SECRET`.
  - Due configurations are processed in priority order, at most `MONITORING_BATCH_SIZE` per call (default 10).
  - One asset failing does not stop the batch.
  - The endpoint is **not** exposed through the web bridge (e2e check).
  - Options: a GitHub Actions cron job calling the API with `curl` (free; this wakes the Render service), or Supabase `pg_cron` + `pg_net`.

The UI states the scheduler status ("no scheduler configured" or "scheduler secret configured") and never claims 24/7 monitoring. Even with a scheduler, delivery depends on the free host waking up; nothing here has been operationally verified.

## 4. Failure handling

- When a provider is unreachable, the execution is recorded as **failed** with the error text.
- The configuration's status becomes `error` with `last_error` set, and `next_due_at` still advances so a failing asset does not block the queue. A later success resets it to `active`.
- The e2e checks verify this path with the build environment's blocked network.

## 5. History

`GET /v1/infrastructure/monitoring` and an asset's `history` endpoint list executions, with exceedance and alert counts.

Retention defaults:

| Table | Retention |
|---|---|
| `monitoring_executions` | 90 days |
| `threshold_exceedance_events` | 365 days |
| `exposure_records` | 60 days |

Retention runs through `apply_retention()` (schedule it with `pg_cron`).

## 6. Orbital assets

Threshold monitoring of spacecraft is not active in Phase 3. Orbital exposure is on demand, and scheduled orbital monitoring belongs to Phase 5. The monitoring endpoint returns a clear 422 for spacecraft.
