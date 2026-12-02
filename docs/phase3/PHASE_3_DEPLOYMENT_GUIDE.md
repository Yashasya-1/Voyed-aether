# Phase 3 — Deployment Guide

Nothing has been deployed by the build session. The Phase 1 and Phase 2 guides still apply; this page covers what Phase 3 adds.

## 1. Database (existing Supabase project)

1. Supabase → **SQL Editor** → New query → paste all of **`database/supabase_upgrade_to_phase3.sql`** → **Run**.
   - It includes the Phase 2 upgrade, so a project that never ran the Phase 2 file needs only this one.
   - It is idempotent.
   - Verified path: Phase 1 schema → upgrade → re-run → all RLS suites pass.
2. Check the result:
   - `select count(*) from asset_categories where group_code is not null;` should return **39**.
   - `select * from data_retention_policies;` should include `exposure_records`.
3. Recommended: schedule retention with
   `create extension if not exists pg_cron; select cron.schedule('aether-retention', '17 3 * * *', $$select public.apply_retention()$$);`

## 2. API (Render)

New dependencies are shapely, defusedxml, pymsis (it bundles NRLMSIS 2.0 and runs offline) and python-multipart, all binary wheels. Rebuild the service.

| Variable | Needed for |
|---|---|
| `SUPABASE_SERVICE_ROLE_KEY` | **required** for storing exposure records, monitoring executions and alerts (server only) |
| `MONITORING_CRON_SECRET` | optional; enables `POST /v1/infrastructure/monitoring/run-due` for an external scheduler. Generate it with `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Never put it in the web app. |
| `MONITORING_BATCH_SIZE` (10), `IMPORT_MAX_FEATURES` (1000) | bounds |
| `FIRMS_MAP_KEY` | optional; fire proximity |

## 3. Scheduled monitoring (optional, free)

Free hosting has no background workers. To evaluate due assets periodically, call the endpoint from an external scheduler. An example GitHub Actions workflow (create it yourself, with the repository secrets `AETHER_API_URL` and `MONITORING_CRON_SECRET`):

```yaml
on: { schedule: [{ cron: "7 */6 * * *" }] }
jobs:
  run-due:
    runs-on: ubuntu-latest
    steps:
      - run: curl -fsS -X POST "$URL/v1/infrastructure/monitoring/run-due" -H "X-Aether-Cron-Secret: $SECRET" --max-time 600
        env: { URL: "${{ secrets.AETHER_API_URL }}", SECRET: "${{ secrets.MONITORING_CRON_SECRET }}" }
```

- The first call may take about a minute while Render Free wakes up.
- The UI still says monitoring is on demand unless the secret is configured.
- Continuous monitoring is **not** claimed.

## 4. Web (Vercel)

No new variables. Redeploy. The Phase 1 URL `/infrastructure/asset-registry` redirects to `/infrastructure/terrestrial`.

## 5. Real-data validation without local setup

GitHub → **Actions → Scientific demonstrations (live data) → Run workflow**. It runs on GitHub's runners, which have internet access and a throwaway PostGIS database, so no Supabase project or secrets are used. Download the `scientific-demonstrations` artifact.

## 6. Network allow-list additions

| Host | Use |
|---|---|
| `api.open-meteo.com` | multi-point forecasts and the **elevation API** (Copernicus DEM GLO-90) |

All other Phase 3 calls use hosts already on the Phase 2 list (CelesTrak, GFZ, NASA FIRMS). NRLMSIS runs locally.

## 7. Post-deployment checks (on your Supabase)

1. Sign in as an analyst and register a point asset. Check that it appears on `/infrastructure`.
2. Add a parameter with "Manufacturer spec" and no reference. Expect a validation error.
3. Run an exposure assessment. Check that the record appears under Historical → Assessment history. This confirms the service key is configured.
4. Sign in as a user from **another organisation** and open the asset URL. Expect "Asset not available" (404).
5. Run monitoring with a threshold. As an org admin, acknowledge the alert on `/infrastructure/alerts`.
