# Voyed Aether

**Earth and space infrastructure intelligence platform by Voyed.** Phase 1 foundation: secure
multi-tenant web application, scientific API, PostGIS database with row-level security, and the first
two scientific engines (geomagnetic Kp classification and SGP4 orbit propagation).

Every scientific value the platform shows is labelled **observed, forecast, historical, simulated or
derived**, with its source, time and limitations. When data is unavailable the platform says so; it
never substitutes invented values. Modules that are not built yet show their real development status.

![Mission Control](docs/screenshots/03-dashboard-desktop.png)

## What works today (v0.1.0)

| Area | Status |
|---|---|
| Login, password recovery, sessions, sign-out (Supabase Auth, invite-only) | ✅ |
| Roles: super admin, org admin, analyst, viewer — enforced in UI, server, API and Postgres RLS | ✅ |
| Tenant isolation (28 RLS tests on real PostgreSQL + PostGIS) | ✅ |
| Mission Control: Cesium 3D globe, satellite trajectories + playback, infrastructure markers, panels | ✅ |
| NOAA SWPC Kp + NOAA G-scale (observed, provisional) | ✅ experimental |
| CelesTrak element sets + SGP4 positions/ground tracks (derived estimates) | ✅ experimental |
| Asset registry, organisation & user management, data-source catalogue, system health | ✅ basic |
| Earth hazards, solar wind/imagery, risk engine, AI assistant, PDF reports | ⏳ Phases 2–7 ([roadmap](docs/roadmap.md)) |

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
pip install -r services/api/requirements-dev.txt && pip install -e engines
cd apps/web && npm install && cd ../..          # postinstall copies CesiumJS assets

# 2. Configure
cp services/api/.env.example services/api/.env  # fill SUPABASE_URL, SUPABASE_ANON_KEY, SUPABASE_SERVICE_ROLE_KEY
cp apps/web/.env.example apps/web/.env.local     # fill NEXT_PUBLIC_SUPABASE_URL/ANON_KEY, AETHER_API_URL=http://localhost:8000

# 3. Database (once per Supabase project)
DATABASE_URL='postgresql://postgres:…@db.<ref>.supabase.co:5432/postgres' ./scripts/db-apply.sh
#    then create your user in Supabase and run scripts/bootstrap-super-admin.sql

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

## Tests

```bash
make test-python   # ruff + engines + worker + API      (64 tests)
make test-db       # migrations + 28 RLS assertions on a throwaway PostGIS cluster
make test-web      # eslint + tsc + vitest (31) + production build
make e2e           # full stack with Supabase test double (39 checks); CHROME_PATH=… adds browser check
```
Latest results and what could not be executed: [docs/test-report.md](docs/test-report.md).

## Documentation
[Architecture](docs/architecture.md) · [Engineering decisions](docs/decisions.md) ·
[Database & ERD](docs/database.md) · [Supabase setup](docs/supabase-setup.md) ·
[Deployment](docs/deployment.md) · [Data sources](docs/data-sources.md) · [Security](docs/security.md) ·
[Risk methodology](docs/risk-methodology.md) · [Validation](docs/validation.md) ·
[Costs & free tiers](docs/costs.md) · [Roadmap](docs/roadmap.md) · [Changelog](CHANGELOG.md)

## Known limitations
- Not yet run against a real Supabase project or deployed; see the test report.
- CelesTrak's live JSON response was not reachable from the build environment; confirm on first deploy.
- Free tiers: Supabase pauses idle projects; Render free API cold-starts (~1 min); Vercel Hobby is non-commercial only.
- No CSP, API rate limiting or MFA UI yet (Phase 8). Place-name geocoding and region selection on the globe are not implemented.
- Scientific engines are `experimental`, not `validated`; see [validation](docs/validation.md).

All outputs are advisory and must be reviewed by qualified professionals before operational use.
