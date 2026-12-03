# Phase 4.5 — Production Configuration

Secrets are entered **only** in the Vercel, Render and Supabase dashboards. They are never committed and never pasted into chat.

## Topology

```
Browser ──HTTPS──▶ Vercel (Next.js, apps/web)  ──server-side bridge /api/aether/* ──▶ Render (FastAPI, services/api)
                         │                                                            │
                         └────────── Supabase Auth (cookies, SSR) ◀───────────────────┘ Supabase Postgres (RLS)
```

The browser never calls Render directly. The bridge forwards only allow-listed paths with the user's access token.

## Variables

| Where | Variable | Value |
|---|---|---|
| Vercel | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Supabase project URL and anon key |
| Vercel | `AETHER_API_URL` | `https://voyed-aether-api.onrender.com` (server-side only) |
| Vercel | `SITE_URL` | `https://voyed-aether.vercel.app` |
| Render | `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`, `SUPABASE_SERVICE_ROLE_KEY` | from Supabase → Project settings → API |
| Render | `CORS_ORIGINS` | `https://voyed-aether.vercel.app` |
| Render | `PUBLIC_SITE_URL` | `https://voyed-aether.vercel.app` |
| Render | `FIRMS_MAP_KEY` (optional) | NASA FIRMS key. Without it, wildfire detections report `credentials_missing`. |
| Supabase → Auth → URL configuration | Site URL | `https://voyed-aether.vercel.app` |
| Supabase → Auth → URL configuration | Redirect URLs | `https://voyed-aether.vercel.app/**` |

After changing Vercel variables, **redeploy** (variables apply to new deployments only).

## Database

Run `database/supabase_upgrade_to_v0_4_6.sql` once in the Supabase SQL editor. The script is idempotent; it was verified locally from v0.3.0, v0.4.0 and v0.4.5-core with every RLS suite passing. Then run:

```sql
select public.aether_schema_report();
```

It must show `phase45_reliability: true` and list `0009_phase46_ui` among the recorded migrations.

## Verification status (honest)

| Check | Status |
|---|---|
| Web app serves the sign-in page | Verified 3 Dec 2026 (v0.4.1 build) |
| API healthy | Reported by the owner (Render dashboard, v0.4.1). The API is not reachable from this build environment, and Render answers robots-disallow while asleep. |
| Variables above | **Not verified**: owner action |
| v0.4.6 deployed | **No.** It is deployed only after the owner pushes, and is verified with the smoke test. |
| Production smoke test | `tests/e2e/prod_smoke.mjs`. The owner runs it with their own credentials (read-only, runs once, no keep-alive). |
