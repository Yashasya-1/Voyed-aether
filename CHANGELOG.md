# Changelog

All notable changes to Voyed Aether. Format: [Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.

## [0.1.0] — 2026-12-02 — Phase 0 + Phase 1 foundation

### Added
- Monorepo: `apps/web` (Next.js 16), `services/api` (FastAPI), `services/scientific-engine` (job worker),
  `engines/aether_engines` (pure scientific code), `database/` (migrations, policies, seeds, tests).
- Supabase Auth integration: login (show/hide password, remember-me, loading and error states),
  forgot/update password via server-side `token_hash` verification, POST-only sign-out, invite-only accounts.
- Role model: platform super administrator + per-organisation `org_admin`, `analyst`, `viewer`;
  permission table driving RLS; server-side checks in proxy, server components and API.
- PostGIS schema for 26 tables covering tenancy, assets, satellites, observations, forecasts, events, models,
  jobs, results, risk, reports, alerts, audit and health; RLS on every table; 28 RLS acceptance tests.
- Mission Control dashboard with Earth/Space toggle, UTC clock, CesiumJS globe (no ion token) with
  SGP4-propagated satellite trajectories, timeline playback, infrastructure markers, coordinate/name search,
  click-to-read coordinates, layer toggles and legend; tabular fallback without WebGL.
- Live-data slice: NOAA SWPC planetary Kp with NOAA G-scale classification; CelesTrak GP element sets
  propagated with SGP4 — all wrapped in a provenance envelope (data class, source, retrieval time,
  methodology, limitations, freshness).
- Asset registry (create, search, filter, archive), organisation and user management (invitations via API),
  data-source catalogue, system health, analysis history, alerts, settings.
- Honest module status pages for every not-yet-implemented module (no placeholder data).
- CI workflow, Dockerfiles, docker-compose, Render blueprint, documentation set, end-to-end and browser checks.

### Security
- Service-role key confined to the API; client bundle scanned for server-only secrets in CI.
- Self-promotion to super admin blocked by trigger; users cannot forge job status or write reference data.
