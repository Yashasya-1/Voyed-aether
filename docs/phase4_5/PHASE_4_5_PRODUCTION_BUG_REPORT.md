# Phase 4.5 — Production Bug Report

Defects in the code paths production uses, and configuration gaps in the live deployment, with their resolution. We could not sign in to production from the build environment; rows marked *expected* follow from the configuration, not from an observation.

| # | Symptom in production | Root cause | Fix | Test |
|---|---|---|---|---|
| P-01 | *Expected, not observed by us:* invitation and password-reset links would point to Supabase's default Site URL | Supabase Site URL / redirect URLs not yet configured | Configuration: `PRODUCTION_CONFIGURATION.md` | Owner action; checked by the smoke test |
| P-02 | *Expected, not observed by us:* the API would refuse cross-origin calls from the web domain | `CORS_ORIGINS` / `PUBLIC_SITE_URL` not yet set on Render (the bridge is server-to-server, so normal pages are unaffected) | Configuration | Owner action |
| P-03 | After 15 idle minutes, the first backend request fails or takes about a minute, and pages showed a generic "Backend is unreachable" | Render free instance asleep (≈ 50–60 s cold start) | One shared cold-start state: automatic bounded retry (5→20 s, 120 s budget) with a countdown; a topbar service indicator | `phase46.test.ts` (failure kinds); e2e |
| P-04 | Analyses submitted while a deploy restarted vanished | In-process tasks | Durable queue (leases, recovery, explicit "Interrupted" after the retry limit) | RLS J01–J16, API `test_phase45_jobs.py` |
| P-05 | Double-clicking "Run" queued two identical analyses | No de-duplication | `dedupe_key` + partial unique index; the API returns 409 with the existing job id | J01, API test |
| P-06 | Infrastructure overview map never showed assets | API/DB bbox limit 400 deg² < requested 1600 deg² | Limit 3600 deg² (API + migration 0009) | Q15, J24, API regression test; browser run shows no 422 |
| P-07 | `/dashboard`, `/administration/*` and other bookmarked URLs were broken after the redesign | IA change | 16 permanent redirects (`route-redirects.ts`) | unit test + 6 e2e redirect checks |
| P-08 | **Observed by the owner:** the Render deploy failed with `libexpat.so.1: cannot open shared object file` | rasterio ≥ 1.5 wheels need the system libexpat; `python:3.12-slim` lacks it | `libexpat1` installed in the Dockerfile, with a build-time import check | CI job `api-image` builds and starts the image and checks `/health` |

Production verification of P-01 and P-02 depends on the owner's configuration and on `prod_smoke.mjs`.
