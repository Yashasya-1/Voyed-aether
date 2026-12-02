# Voyed Aether

**Earth and space infrastructure intelligence platform by Voyed.** Version 0.2.0 (Phase 2): secure
multi-tenant web application, scientific API, PostGIS database with row-level security, a live-data
ingestion framework over nine public scientific sources, and the AETHER-SW-001 / AETHER-ENV-001 detection
engines, raster/spectral-index processing and SGP4 orbital analysis.

> **Validation status:** Phase 2 is implemented and tested offline, but the real-data demonstrations could not
> run in the build environment (no network access). It is **not yet scientifically validated** — run
> `scripts/check_connectivity.py` and `scripts/run_demonstrations.py` on a networked machine
> ([details](docs/phase2/PHASE_2_SCIENTIFIC_VALIDATION.md)).

Every scientific value the platform shows is labelled **observed, forecast, historical, simulated or
derived**, with its source, time and limitations. When data is unavailable the platform says so; it
never substitutes invented values. Modules that are not built yet show their real development status.

![Mission Control](docs/screenshots/03-dashboard-desktop.png)

![Space weather dashboard](docs/phase2/screenshots/p2-01-space-weather.png)

## What works today (v0.2.0)

| Area | Status |
|---|---|
| Login, password recovery, sessions, sign-out (Supabase Auth, invite-only) | ✅ |
| Roles: super admin, org admin, analyst, viewer — enforced in UI, server, API and Postgres RLS | ✅ |
| Tenant isolation (28 RLS tests on real PostgreSQL + PostGIS) | ✅ |
| Mission Control: Cesium 3D globe, satellite trajectories + playback, infrastructure markers, panels | ✅ |
| Space weather: Kp (SWPC estimate, GFZ definitive), Dst, L1 solar wind & IMF, GOES X-ray & protons, flares, alerts, official NOAA R/S/G scales, SDO imagery | ✅ implemented · ⏳ live validation |
| AETHER-SW-001 storm/flare/radiation/high-speed-wind/Bz detection (reproduces May 2024 G5 from definitive Kp) | ✅ experimental |
| Atmosphere: GFS/ECMWF forecasts, ERA5, NASA POWER climatology; AETHER-ENV-001 heat/rain/wind/pressure + trend | ✅ implemented · ⏳ live validation |
| Earth observation: Sentinel-2 NDVI / NDWI (McFeeters), FIRMS fires (needs free key), multi-format raster engine | ✅ implemented · ⏳ live validation |
| CelesTrak catalogue search + SGP4 positions/ground tracks/orbital parameters (Vallado 2006 verified) | ✅ experimental |
| Scientific workspace: submit, monitor, results, download, save analyses | ✅ |
| Data-source monitor with manual refresh; connectivity diagnostic; demonstration runner | ✅ |
| Asset registry, organisation & user management, system health | ✅ basic |
| GPM, MODIS/VIIRS products, Sentinel-1, geostationary imagery, risk engine, AI assistant, PDF reports | ⏳ Phases 3–7 ([roadmap](docs/roadmap.md)) |

## Repository layout

```
voyed-aether/
├── apps/web/                    Next.js 16 (App Router, TypeScript, Tailwind v4, shadcn-pattern UI, CesiumJS, ECharts)
├── services/api/                FastAPI: JWT verification, science endpoints, invitations
├── services/scientific-engine/  Postgres-queue job worker (Docker)
├── engines/aether_engines/      Pure scientific engines (space_weather, orbital_mechanics, + planned)
├── packages/shared-types/       OpenAPI contract + envelope types
├── packages/configuration/      Platform constants
├── database/                    migrations/ · policies/ · seeds/ · tests/
├── tests/e2e/                   Full-stack and browser checks (with Supabase test double)
├── scripts/                     db-apply, test-db, e2e-local, bootstrap-super-admin.sql
├── infrastructure/render.yaml   Backend deployment blueprint
├── docs/                        Architecture, decisions, database/ERD, setup, deployment, security, costs, tests
└── .github/workflows/ci.yml     Lint, tests, RLS tests, build, secret scan, e2e
```

## Local development

Prerequisites: Node 20+ (22 tested), Python 3.11+ (3.12/3.13 tested), a Supabase project
([setup guide](docs/supabase-setup.md)). For database tests: PostgreSQL 15+ with PostGIS 3.

```bash
# 1. Install
python3 -m venv .venv && source .venv/bin/activate
pip install -r services/api/requirements-dev.txt && pip install -e "engines[geo,ml]"
cd apps/web && npm install && cd ../..          # postinstall copies CesiumJS assets

# 2. Configure
cp services/api/.env.example services/api/.env  # fill SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY
cp apps/web/.env.example apps/web/.env.local     # fill NEXT_PUBLIC_SUPABASE_URL/ANON_KEY, AETHER_API_URL=http://localhost:8000

# 3. Database (once per Supabase project)
DATABASE_URL='postgresql://postgres:…@db.<ref>.supabase.co:5432/postgres' ./scripts/db-apply.sh
#    then create your user in Supabase and run scripts/bootstrap-super-admin.sql
#    Existing Phase 1 project? Paste database/supabase_phase2_upgrade.sql into the Supabase SQL editor instead.

# 3b. Check scientific endpoints and run the real-data demonstrations (needs network access)
python scripts/check_connectivity.py
python scripts/run_demonstrations.py

# 4. Run
make dev-api      # http://localhost:8000/docs
make dev-web      # http://localhost:3000
```

## Environment variables

| Variable | Component | Browser-visible | Purpose |
|---|---|:-:|---|
| `NEXT_PUBLIC_SUPABASE_URL` | web | yes | Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | web | yes | Publishable key (safe: RLS everywhere) |
| `AETHER_API_URL` | web | **no** | Where the Next server reaches the API |
| `SITE_URL` | web | **no** | Absolute URL for email redirects |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | api | — | Token verification and RLS-scoped reads |
| `SUPABASE_SERVICE_ROLE_KEY` | api, worker | **never** | Invitations; worker job updates |
| `SUPABASE_JWT_SECRET` | api | **never** | Only for legacy HS256 projects |
| `CORS_ORIGINS`, `PUBLIC_SITE_URL` | api | — | Allowed web origins; invite redirect base |
| `DATABASE_URL` | scripts | **never** | Applying migrations |
| `FIRMS_MAP_KEY` | api | **never** | Optional: NASA FIRMS fire layers (free key) |
| `MAX_CONCURRENT_JOBS`, `JOB_TIMEOUT_SECONDS`, `RASTER_CACHE_*`, `RATE_LIMIT_PER_MINUTE` | api | — | Resource bounds (see `.env.example`) |

## Tests

```bash
make test-python   # ruff + engines + worker (110) + API (67)
make test-db       # migrations + 28 Phase 1 and 15 Phase 2 RLS assertions on a throwaway PostGIS cluster
make test-web      # eslint + tsc + vitest (31) + production build
make e2e           # full stack with Supabase test double (59 checks); CHROME_PATH=… adds browser check
```
Latest results and what could not be executed: [Phase 2 test results](docs/phase2/PHASE_2_TEST_RESULTS.md)
(Phase 1: [docs/test-report.md](docs/test-report.md)).

## Documentation
[Architecture](docs/architecture.md) · [Engineering decisions](docs/decisions.md) ·
[Database & ERD](docs/database.md) · [Supabase setup](docs/supabase-setup.md) ·
[Deployment](docs/deployment.md) · [Data sources](docs/data-sources.md) · [Security](docs/security.md) ·
[Risk methodology](docs/risk-methodology.md) · [Validation](docs/validation.md) ·
[Costs & free tiers](docs/costs.md) · [Roadmap](docs/roadmap.md) · [Changelog](CHANGELOG.md)

**Phase 2:** [Audit](docs/phase2/PHASE_2_INITIAL_AUDIT.md) · [Source catalogue](docs/phase2/PHASE_2_DATA_SOURCE_CATALOGUE.md) ·
[Licensing](docs/phase2/PHASE_2_DATA_LICENSING.md) · [Ingestion](docs/phase2/PHASE_2_DATA_INGESTION_ARCHITECTURE.md) ·
[Earth observation](docs/phase2/PHASE_2_EARTH_OBSERVATION_ENGINE.md) · [Atmosphere](docs/phase2/PHASE_2_ATMOSPHERIC_ENGINE.md) ·
[Space weather](docs/phase2/PHASE_2_SPACE_WEATHER_ENGINE.md) · [Orbital](docs/phase2/PHASE_2_ORBITAL_ENGINE.md) ·
[Anomaly detection](docs/phase2/PHASE_2_ANOMALY_DETECTION.md) · [Database](docs/phase2/PHASE_2_DATABASE_CHANGES.md) ·
[API](docs/phase2/PHASE_2_API_DOCUMENTATION.md) · [Scientific validation](docs/phase2/PHASE_2_SCIENTIFIC_VALIDATION.md) ·
[Tests](docs/phase2/PHASE_2_TEST_RESULTS.md) · [Deployment](docs/phase2/PHASE_2_DEPLOYMENT_GUIDE.md) ·
[Resources](docs/phase2/PHASE_2_RESOURCE_CONSUMPTION.md) · [Limitations](docs/phase2/PHASE_2_KNOWN_LIMITATIONS.md) ·
[Final verdict](docs/phase2/PHASE_2_FINAL_VERDICT.md) · [Phase 3 plan](docs/phase2/PHASE_3_EXECUTION_PLAN.md)

## Known limitations
- Not yet run against a real Supabase project or deployed; see the test report.
- No scientific provider was reachable from the build environment; live behaviour must be confirmed with the diagnostic and demonstration scripts.
- Analysis jobs run in the API process (no always-on worker on free hosting); no scheduled ingestion or continuous monitoring.
- Open-Meteo's free API is non-commercial; see [licensing](docs/phase2/PHASE_2_DATA_LICENSING.md).
- Free tiers: Supabase pauses idle projects; Render free API cold-starts (~1 min); Vercel Hobby is non-commercial only.
- No CSP or MFA UI yet (Phase 8).
- Scientific engines are `experimental`, not `validated`; see [validation](docs/validation.md).

All outputs are advisory and must be reviewed by qualified professionals before operational use.
