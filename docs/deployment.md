# Deployment

Nothing in this repository has been deployed by the build session; the procedure below is untested
against live accounts and should be followed step by step, checking each result.

## Topology

```
Browser ──HTTPS──▶ Vercel (Next.js, apps/web)
                     │  server-side only, user's JWT forwarded
                     ▼
                   Render (FastAPI, services/api, Docker)  ──▶ NOAA SWPC, CelesTrak (public data)
                     │
Browser/Next/API ──▶ Supabase (Auth, Postgres+PostGIS with RLS, Storage)
                   Worker (services/scientific-engine) — optional, any Docker host
```

## 1. Supabase
Follow [supabase-setup.md](supabase-setup.md).

## 2. Backend API (Render free web service)

1. Push the repository to GitHub.
2. In Render: **New → Blueprint**, select the repo, and point it at `infrastructure/render.yaml`
   (or copy that file to the repo root as `render.yaml`).
3. Set the secret environment variables in the Render dashboard:
   `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`,
   `SUPABASE_JWT_SECRET` (only for legacy HS256 projects), `CORS_ORIGINS=https://YOUR-WEB-DOMAIN`,
   `PUBLIC_SITE_URL=https://YOUR-WEB-DOMAIN`, and a real contact in `UPSTREAM_USER_AGENT`.
4. Verify: `curl https://YOUR-API.onrender.com/health` → `{"status":"ok",…}`.

Free-tier behaviour to expect: the service spins down after 15 minutes without traffic and takes about
a minute to wake. The web app's backend calls time out after 20 s and show "Backend request timed out"
rather than invented values, so the first dashboard load after idle may show unavailable panels.
Render grants 750 free instance-hours per workspace per month.

**Alternatives** (verify current terms before choosing): any Docker host works — the image listens on
`$PORT`. Fly.io, Koyeb, Google Cloud Run and Railway all run the same `services/api/Dockerfile`.

## 3. Web app (Vercel)

1. **Add New → Project**, import the repository, set **Root Directory** to `apps/web`.
   Framework preset: Next.js. Build command and output: defaults.
2. Environment variables (Production and Preview):

   | Name | Value | Exposed to browser? |
   |---|---|---|
   | `NEXT_PUBLIC_SUPABASE_URL` | Supabase project URL | yes |
   | `NEXT_PUBLIC_SUPABASE_ANON_KEY` | publishable/anon key | yes (safe: RLS) |
   | `AETHER_API_URL` | `https://YOUR-API.onrender.com` | **no** |
   | `SITE_URL` | `https://YOUR-WEB-DOMAIN` | **no** |

   Never add `SUPABASE_SERVICE_ROLE_KEY` to Vercel — the web app does not need it.
3. Deploy, then add the Vercel domain to Supabase **Redirect URLs** and to the API's `CORS_ORIGINS`.
4. `postinstall` copies CesiumJS runtime assets into `public/cesium`; no Cesium ion token is used.

**Licensing note:** Vercel's Hobby (free) plan is restricted to personal, non-commercial use. A
commercial Voyed Aether deployment requires Vercel Pro (or another host such as Netlify, Cloudflare,
Render or a container platform running `next start`).

## 4. Worker (optional in Phase 1)

```bash
docker build -f services/scientific-engine/Dockerfile -t voyed-aether-worker .
docker run -e SUPABASE_URL=... -e SUPABASE_SERVICE_ROLE_KEY=... voyed-aether-worker
```
Render's free plan does not include background workers; run the worker locally or on a paid/other host.
No Phase 1 UI submits jobs yet, so the worker can be deferred.

## 5. Post-deployment verification checklist

- [ ] `/dashboard` without a session redirects to `/login`.
- [ ] Wrong password shows "Incorrect email address or password."
- [ ] Super-admin sign-in reaches Mission Control; the globe renders.
- [ ] Kp panel shows either live SWPC data with its retrieval time, or an explicit "unavailable" box.
- [ ] Orbital Monitoring lists propagated positions labelled **Derived**.
- [ ] A second organisation's user cannot see the first organisation's assets.
- [ ] Password reset email arrives (custom SMTP) and the link reaches `/update-password`.
- [ ] Browser dev tools → Sources: search for `service_role` → no results.
