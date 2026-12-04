# Phase 4.5 / 4.6 — Deployment Guide (v0.4.6 / v0.4.7)

Deploy only after the local gates pass: `scripts/test-db.sh`, `pytest` (engines, API), `npm run lint && npx tsc --noEmit && npx vitest run && npx next build` in `apps/web`, and `scripts/e2e-local.sh` with `CHROME_PATH` set (this includes the UI regression gate).

## Order

1. **Database first.** In Supabase → SQL editor, run `database/supabase_upgrade_to_v0_4_6.sql` once. It is idempotent and contains no secrets. Check the result with `select public.aether_schema_report();`.
2. **API (Render).** Push to the branch the Blueprint (`render.yaml`) watches, and Render redeploys. Set `CORS_ORIGINS` and `PUBLIC_SITE_URL` to the web origin. Optionally set `FIRMS_MAP_KEY`.
3. **Web (Vercel).** Push. Set `SITE_URL`, then **Redeploy** so that variables take effect. The root directory is `apps/web`.
4. **Supabase Auth.** Site URL `https://voyed-aether.vercel.app`; redirect URL `https://voyed-aether.vercel.app/**`.
5. **Verify** from your own computer (read-only, runs once):
   ```powershell
   cd tests/e2e; npm install
   $env:PROD_WEB="https://voyed-aether.vercel.app"; $env:PROD_EMAIL="you@…"; $env:PROD_PASSWORD="…"
   node prod_smoke.mjs
   ```
   Every check must pass. Pay particular attention to "API version is 0.4.7" and "database upgraded to v0.4.6 schema".

## Rollback

* **Web:** in Vercel → Deployments, promote the previous deployment.
* **API:** in Render → Deploys, roll back.
* **Database:** the v0.4.6 upgrade only adds tables, columns and functions, and widens one limit. There is no destructive step and no data migration. Running the v0.4.1 API against the upgraded schema has not been tested. It is expected to work, because v0.4.1 selects explicit columns, but an identical duplicate submission would be refused by the new unique index instead of being queued twice.
* **Model deployments:** `rollback_model(engine, reason)` (super-admin).

## What is not deployed automatically

Nothing in this release is pushed or deployed by the development environment. The owner performs steps 1–5.

## v0.4.7 map check (manual, 1 minute)

Open **Earth Intelligence** and zoom into a city. The default "Satellite + labels" basemap should show sharp 10 m imagery with place names. If the map shows the note "the high-resolution tile service could not be reached", check that the browser or network can reach `tiles.maps.eox.at`. There is no database change in v0.4.7.
