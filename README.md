# Voyed Aether

**Earth and space infrastructure intelligence platform by Voyed.** Version 0.3.0 (Phase 3): secure
multi-tenant web application, scientific API, PostGIS database with row-level security, a live-data
ingestion framework over public scientific sources, detection engines, and **terrestrial and orbital
infrastructure intelligence** — an asset registry with geometry and provenance-tracked engineering
parameters, environmental exposure (AETHER-EXP-E01/S01), geodesy (AETHER-GEO-001), preliminary drag,
operational thresholds (THR-001), monitoring and deduplicated alerts.

> **Validation status:** Phases 2 and 3 are implemented and tested (offline and against real PostgreSQL + RLS),
> but the real-data demonstrations could not run in the build environment (no network access). Environmental
> exposure is **not yet scientifically validated**. Run **GitHub Actions → "Scientific demonstrations (live data)"**,
> or `scripts/run_demonstrations.py` / `scripts/run_phase3_demonstrations.py` on a networked machine
> ([Phase 3 validation](docs/phase3/PHASE_3_SCIENTIFIC_VALIDATION.md), [verdict](docs/phase3/PHASE_3_FINAL_VERDICT.md)).
>
> Voyed Aether does **not** certify structural safety, grant aircraft or spacecraft operational clearance, or
> produce failure probabilities. Its "digital representations" are not validated digital twins.

Every scientific value the platform shows is labelled **observed, forecast, historical, simulated or
derived**, with its source, time and limitations. When data is unavailable the platform says so; it
never substitutes invented values. Modules that are not built yet show their real development status.

![Mission Control](docs/screenshots/03-dashboard-desktop.png)

![Space weather dashboard](docs/phase2/screenshots/p2-01-space-weather.png)

## What works today (v0.3.0)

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
| **Infrastructure registry**: 39 types in 5 groups; point/line/polygon/multi geometry drawn on the globe, searched or imported (CSV, GeoJSON, KML/KMZ, GeoPackage); groups, priorities, archive, audit history, export | ✅ |
| Engineering parameters with provenance (source, reference, confidence, verified); unknowns explicit; nothing invented | ✅ |
| Spacecraft registration from CelesTrak or manual TLE; element-set history; orbit class; mass/area/C_d with provenance | ✅ · ⏳ live validation |
| AETHER-GEO-001 geodesy (Karney ellipsoidal distance/area, buffers, overlap, sampling, raster zonal stats, Horn slope, DEM terrain) | ✅ validated vs references |
| AETHER-EXP-E01 terrestrial exposure (current, forecast, 30-yr climatology, terrain, fires, runway crosswind components) | ✅ implemented · ⏳ live validation |
| AETHER-EXP-S01 orbital exposure (SGP4 timeline, NRLMSIS 2.0 density, space-weather context) + preliminary drag | ✅ · drag ✅ validated offline |
| THR-001 operational thresholds, monitoring executions, deduplicated alerts with acknowledgement/cooldown | ✅ (on demand; scheduler optional) |
| Organisation & user management, system health | ✅ basic |
| Land cover / surface water, Sentinel-1 floods, hazard footprints, risk engine, AI assistant, PDF reports | ⏳ Phases 4–7 ([roadmap](docs/roadmap.md)) |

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
#    Existing Phase 1 or 2 project? Paste database/supabase_upgrade_to_phase3.sql into the Supabase SQL editor instead.

# 3b. Check scientific endpoints and run the real-data demonstrations (needs network access)
python scripts/check_connectivity.py
python scripts/run_demonstrations.py
python scripts/run_phase3_demonstrations.py   # needs local PostgreSQL + PostGIS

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
| `MONITORING_CRON_SECRET` | api | **never** | Optional: enables the scheduler endpoint `monitoring/run-due` |
| `MAX_CONCURRENT_JOBS`, `JOB_TIMEOUT_SECONDS`, `RASTER_CACHE_*`, `RATE_LIMIT_PER_MINUTE` | api | — | Resource bounds (see `.env.example`) |

## Tests

```bash
make test-python   # ruff + engines + worker (159) + API (93, Phase 3 against real PostgreSQL)
make test-db       # migrations + 28 Phase 1, 15 Phase 2 and 29 Phase 3 RLS assertions on a throwaway PostGIS cluster
make test-web      # eslint + tsc + vitest (40) + production build
make e2e           # full stack with Supabase test double (92 checks); CHROME_PATH=… adds browser checks
```
Latest results and what could not be executed: [Phase 3 test results](docs/phase3/PHASE_3_TEST_RESULTS.md)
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

**Phase 3:** [Audit](docs/phase3/PHASE_3_INITIAL_AUDIT.md) · [Classification](docs/phase3/PHASE_3_INFRASTRUCTURE_CLASSIFICATION.md) ·
[Registry](docs/phase3/PHASE_3_ASSET_REGISTRY.md) · [Terrestrial schema](docs/phase3/PHASE_3_TERRESTRIAL_ASSET_SCHEMA.md) ·
[Orbital schema](docs/phase3/PHASE_3_ORBITAL_ASSET_SCHEMA.md) · [Digital representation](docs/phase3/PHASE_3_DIGITAL_REPRESENTATION.md) ·
[Geospatial](docs/phase3/PHASE_3_GEOSPATIAL_ENGINE.md) · [Terrestrial exposure](docs/phase3/PHASE_3_TERRESTRIAL_EXPOSURE_ENGINE.md) ·
[Orbital exposure](docs/phase3/PHASE_3_ORBITAL_EXPOSURE_ENGINE.md) · [Drag](docs/phase3/PHASE_3_ATMOSPHERIC_DRAG_FOUNDATION.md) ·
[Thresholds](docs/phase3/PHASE_3_THRESHOLD_ENGINE.md) · [Vulnerability](docs/phase3/PHASE_3_VULNERABILITY_FRAMEWORK.md) ·
[Monitoring](docs/phase3/PHASE_3_MONITORING_ARCHITECTURE.md) · [Database](docs/phase3/PHASE_3_DATABASE_MIGRATIONS.md) ·
[API](docs/phase3/PHASE_3_API_DOCUMENTATION.md) · [Security](docs/phase3/PHASE_3_SECURITY_VALIDATION.md) ·
[Scientific validation](docs/phase3/PHASE_3_SCIENTIFIC_VALIDATION.md) · [Demonstrations](docs/phase3/PHASE_3_DEMONSTRATION_RESULTS.md) ·
[Tests](docs/phase3/PHASE_3_TEST_RESULTS.md) · [Resources](docs/phase3/PHASE_3_RESOURCE_CONSUMPTION.md) ·
[Deployment](docs/phase3/PHASE_3_DEPLOYMENT_GUIDE.md) · [Limitations](docs/phase3/PHASE_3_KNOWN_LIMITATIONS.md) ·
[Final verdict](docs/phase3/PHASE_3_FINAL_VERDICT.md) · [Traceability](docs/phase3/REQUIREMENTS_TRACEABILITY.md) ·
[Phase 4 plan](docs/phase3/PHASE_4_EXECUTION_PLAN.md)

## Known limitations
- Not yet run against a real Supabase project or deployed; see the test report.
- No scientific provider was reachable from the build environment; live behaviour must be confirmed with the diagnostic and demonstration scripts.
- Analysis jobs run in the API process (no always-on worker on free hosting). Infrastructure monitoring runs on demand or from an external scheduler you configure; continuous 24/7 monitoring is not claimed.
- Land cover, surface water and coastline sources are not integrated yet ([all Phase 3 limitations](docs/phase3/PHASE_3_KNOWN_LIMITATIONS.md)).
- Open-Meteo's free API is non-commercial; see [licensing](docs/phase2/PHASE_2_DATA_LICENSING.md).
- Free tiers: Supabase pauses idle projects; Render free API cold-starts (~1 min); Vercel Hobby is non-commercial only.
- No CSP or MFA UI yet (Phase 8).
- Scientific engines are `experimental`, not `validated`; see [validation](docs/validation.md).

All outputs are advisory and must be reviewed by qualified professionals before operational use.
