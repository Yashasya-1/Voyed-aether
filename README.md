# Voyed Aether

**Earth and space infrastructure intelligence platform by Voyed.** Version 0.4.8 (Phases 4.5 + 4.6, high-resolution maps, first live Phase 4.5 results): secure
multi-tenant web application, scientific API, PostGIS database with row-level security, live-data ingestion,
terrestrial and orbital infrastructure intelligence (Phase 3), and **Earth AI** — satellite flood detection
(AETHER-FLD-001), flood susceptibility screening, extreme-weather indicators and forecast post-processing,
heatwave, wildfire, drought, cyclone and change-detection engines, resolution-honest data fusion, a
probabilistic forecasting framework with abstention, a scientific model registry with safe artefacts, and a
reproducible, leakage-safe experiment framework. **v0.4.6** adds a durable job queue, controlled model activation with
pre-registered promotion criteria and rollback, a training/inference compatibility gate, and a redesigned interface
in nine workspaces (Overview, Earth, Space, Infrastructure, Analysis, Alerts, Reports, Research, Settings) with a
command palette (Ctrl/Cmd+K), light/dark themes, a standard/research view, an analysis wizard, standard results
pages and printable reports.

> **Phase 4.5 / 4.6 status:** [Phase 4.5 verdict](docs/phase4_5/PHASE_4_5_FINAL_VERDICT.md) ·
> [Phase 4.6 verdict](docs/phase4_6/UI_UX_FINAL_VERDICT.md) · [combined validation](docs/COMBINED_VALIDATION_v0.4.6.md).
> No flood model was promoted: the GRD-trained logistic model is not compatible with the RTC data the API reads, so
> the API keeps its baseline method and says so on every result. First live results (Dec 2026): raw GFS is less accurate
> than persistence at the evaluated Indian stations (no post-processing deployed); heatwave detection flagged 7/7 observable
> IMD 2024 spells; the production-format flood and wildfire checks need a re-run after two script fixes.
>
> **Validation status:** Phases 2–4 are implemented and tested (offline and against real PostgreSQL + RLS). Phase 4's
> flood detection was evaluated on the 446-chip Sen1Floods11 event holdout (GitHub Actions): the best full-coverage
> method (logistic regression) reached test IoU 0.57 [0.48–0.63]; **the API's default split-based threshold scored 0.30**
> ([results](docs/phase4/PHASE_4_EVENT_HOLDOUT_RESULTS.md)). Forecast post-processing has not yet run on real data.
> Run **GitHub Actions → "Scientific demonstrations (live data)"**
> ([Phase 4 validation](docs/phase4/PHASE_4_SCIENTIFIC_VALIDATION.md), [verdict](docs/phase4/PHASE_4_FINAL_VERDICT.md)).
> The platform issues **no probabilities** and claims **no forecast skill** until validated.
>
> Voyed Aether does **not** certify structural safety, grant aircraft or spacecraft operational clearance, or
> produce failure probabilities. Its "digital representations" are not validated digital twins.

Every scientific value the platform shows is labelled **observed, forecast, historical, simulated or
derived**, with its source, time and limitations. When data is unavailable the platform says so; it
never substitutes invented values. Modules that are not built yet show their real development status.

![Overview](docs/phase4_6/screenshots/after/overview-desktop.png)

![Space weather dashboard](docs/phase2/screenshots/p2-01-space-weather.png)

## What works today (v0.4.6)

| Area | Status |
|---|---|
| Login, password recovery, sessions, sign-out (Supabase Auth, invite-only) | ✅ |
| Roles: super admin, org admin, analyst, viewer — enforced in UI, server, API and Postgres RLS | ✅ |
| Tenant isolation (28 RLS tests on real PostgreSQL + PostGIS) | ✅ |
| Overview (what is happening, where, which assets, what needs attention); Earth map workspace with place search and inspector; Cesium 3D globe | ✅ |
| Analysis wizard → durable queue → standard results page → printable report; command palette; alerts centre; capability matrix | ✅ (v0.4.6) |
| Durable jobs (leases, heartbeats, recovery, de-duplication); model activation gated on pre-registered evidence, rollback | ✅ (v0.4.6, tested on PostgreSQL) |
| Space weather: Kp (SWPC estimate, GFZ definitive), Dst, L1 solar wind & IMF, GOES X-ray & protons, flares, alerts, official NOAA R/S/G scales, SDO imagery | ✅ implemented · ⏳ live validation |
| AETHER-SW-001 storm/flare/radiation/high-speed-wind/Bz detection (reproduces May 2024 G5 from definitive Kp) | ✅ experimental |
| Atmosphere: GFS/ECMWF forecasts, ERA5, NASA POWER climatology; AETHER-ENV-001 heat/rain/wind/pressure + trend | ✅ implemented · ⏳ live validation |
| Earth observation: Sentinel-2 NDVI / NDWI (McFeeters), FIRMS fires (needs free key), multi-format raster engine | ✅ implemented · ⏳ live validation |
| CelesTrak catalogue search + SGP4 positions/ground tracks/orbital parameters (Vallado 2006 verified) | ✅ experimental |
| Advanced analysis workspace: submit, monitor, results, download, save analyses | ✅ |
| Data-source monitor with manual refresh; connectivity diagnostic; demonstration runner | ✅ |
| **Infrastructure registry**: 39 types in 5 groups; point/line/polygon/multi geometry drawn on the globe, searched or imported (CSV, GeoJSON, KML/KMZ, GeoPackage); groups, priorities, archive, audit history, export | ✅ |
| Engineering parameters with provenance (source, reference, confidence, verified); unknowns explicit; nothing invented | ✅ |
| Spacecraft registration from CelesTrak or manual TLE; element-set history; orbit class; mass/area/C_d with provenance | ✅ · ⏳ live validation |
| AETHER-GEO-001 geodesy (Karney ellipsoidal distance/area, buffers, overlap, sampling, raster zonal stats, Horn slope, DEM terrain) | ✅ validated vs references |
| AETHER-EXP-E01 terrestrial exposure (current, forecast, 30-yr climatology, terrain, fires, runway crosswind components) | ✅ implemented · ⏳ live validation |
| AETHER-EXP-S01 orbital exposure (SGP4 timeline, NRLMSIS 2.0 density, space-weather context) + preliminary drag | ✅ · drag ✅ validated offline |
| THR-001 operational thresholds, monitoring executions, deduplicated alerts with acknowledgement/cooldown | ✅ (on demand; scheduler optional) |
| Organisation & user management, system health | ✅ basic |
| **AETHER-FLD-001** Sentinel-1 flood / surface-water detection (Lee, GMM bimodality, split-based Otsu/KI, change detection, JRC permanent water), polygons, areas, asset exposure | ✅ · event holdout on 446 chips: production baseline IoU 0.30 (disclosed) |
| AETHER-FLD-002 static HAND/TWI susceptibility screening; GloFAS discharge context | ✅ screening (not a forecast) |
| AETHER-ATM-001 convective/rain/pressure indicators, forecast threshold exposure for assets; MOS post-processing | ✅ indicators · ⏳ MOS blocked pending real data |
| HTW-001 heatwaves (IMD + percentile), FIR-001 clustering + FWI, DRT-001 SPI/SPEI, CYC-001 IBTrACS tracks, CHG-001 change | ✅ software-tested |
| FUS-001 data fusion; PRD-001 forecast records, abstention, calibration gate, GEV | ✅ |
| Model registry (21 models, evidence-based statuses, no pickle), model performance, historical event explorer, forecast workspace | ✅ |
| Hydrological simulation, deep-learning segmentation, risk engine, AI assistant, PDF reports | ⏳ Phases 5–7 ([roadmap](docs/roadmap.md)) |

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
#    Existing project (Phase 1–4.5)? Paste database/supabase_upgrade_to_v0_4_6.sql into the Supabase SQL editor instead.

# 3b. Check scientific endpoints and run the real-data demonstrations (needs network access)
python scripts/check_connectivity.py
python scripts/run_demonstrations.py
python scripts/run_phase3_demonstrations.py   # needs local PostgreSQL + PostGIS
python scripts/run_phase4_demonstrations.py   # Earth AI demos A–J (real Sen1Floods11 chip works offline)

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
make test-python   # ruff + engines (214) + API (154, Phases 3–4.6 against real PostgreSQL)
make test-db       # migrations + 28 / 15 / 29 / 29 / 24 RLS assertions (Phases 1–4.5) on a throwaway PostGIS cluster
make test-web      # eslint + tsc + vitest (57) + production build
make e2e           # full stack with Supabase test double (144 checks); CHROME_PATH=… adds browser checks and the
                   # Phase 4.6 UI gate (axe-core WCAG 2.2 AA, 3 viewports, keyboard, theme)
# Production smoke test (read-only, your own account, runs once): tests/e2e/prod_smoke.mjs
```
Latest results and what could not be executed: [v0.4.6 test results](docs/phase4_5/PHASE_4_5_TEST_RESULTS.md), [UI regression](docs/phase4_6/UI_REGRESSION_TEST_RESULTS.md), [Phase 4 test results](docs/phase4/PHASE_4_TEST_RESULTS.md)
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

**Phase 4:** [Audit](docs/phase4/PHASE_4_INITIAL_AUDIT.md) · [Literature](docs/phase4/PHASE_4_SCIENTIFIC_LITERATURE_REVIEW.md) · [Datasets](docs/phase4/PHASE_4_DATASET_CATALOGUE.md) · [Licensing](docs/phase4/PHASE_4_DATASET_LICENSING.md) · [Training data](docs/phase4/PHASE_4_TRAINING_DATA_ARCHITECTURE.md) · [Flood detection](docs/phase4/PHASE_4_FLOOD_DETECTION_ENGINE.md) · [Flood forecasting](docs/phase4/PHASE_4_FLOOD_FORECASTING_ENGINE.md) · [Atmospheric](docs/phase4/PHASE_4_ATMOSPHERIC_INTELLIGENCE.md) · [Wildfire](docs/phase4/PHASE_4_WILDFIRE_INTELLIGENCE.md) · [Heatwave](docs/phase4/PHASE_4_HEATWAVE_INTELLIGENCE.md) · [Cyclone](docs/phase4/PHASE_4_CYCLONE_INTELLIGENCE.md) · [Drought](docs/phase4/PHASE_4_DROUGHT_INTELLIGENCE.md) · [Change](docs/phase4/PHASE_4_CHANGE_DETECTION.md) · [Fusion](docs/phase4/PHASE_4_MULTIMODAL_DATA_FUSION.md) · [Probabilistic](docs/phase4/PHASE_4_PROBABILISTIC_FORECASTING.md) · [Model registry](docs/phase4/PHASE_4_MODEL_REGISTRY.md) · [Exposure](docs/phase4/PHASE_4_INFRASTRUCTURE_EXPOSURE.md) · [Methodology](docs/phase4/PHASE_4_EXPERIMENTAL_METHODOLOGY.md) · [Model comparison](docs/phase4/PHASE_4_MODEL_COMPARISON_RESULTS.md) · [Event holdout](docs/phase4/PHASE_4_EVENT_HOLDOUT_RESULTS.md) · [Case studies](docs/phase4/PHASE_4_HISTORICAL_CASE_STUDIES.md) · [Validation](docs/phase4/PHASE_4_SCIENTIFIC_VALIDATION.md) · [Database](docs/phase4/PHASE_4_DATABASE_MIGRATIONS.md) · [API](docs/phase4/PHASE_4_API_DOCUMENTATION.md) · [Security](docs/phase4/PHASE_4_SECURITY_VALIDATION.md) · [Demonstrations](docs/phase4/PHASE_4_DEMONSTRATION_RESULTS.md) · [Tests](docs/phase4/PHASE_4_TEST_RESULTS.md) · [Resources](docs/phase4/PHASE_4_RESOURCE_CONSUMPTION.md) · [Deployment](docs/phase4/PHASE_4_DEPLOYMENT_GUIDE.md) · [Limitations](docs/phase4/PHASE_4_KNOWN_LIMITATIONS.md) · [Final verdict](docs/phase4/PHASE_4_FINAL_VERDICT.md) · [Traceability](docs/phase4/REQUIREMENTS_TRACEABILITY.md) · [Model cards](docs/phase4/model_cards/README.md) · [Phase 5 plan](docs/phase4/PHASE_5_EXECUTION_PLAN.md)

**Phase 4.5:** [Audit](docs/phase4_5/PHASE_4_5_INITIAL_AUDIT.md) · [Issues](docs/phase4_5/PHASE_4_5_ISSUE_REGISTER.md) · [Production configuration](docs/phase4_5/PHASE_4_5_PRODUCTION_CONFIGURATION.md) · [Production bugs](docs/phase4_5/PHASE_4_5_PRODUCTION_BUG_REPORT.md) · [Preprocessing audit](docs/phase4_5/PHASE_4_5_FLOOD_PREPROCESSING_AUDIT.md) · [Compatibility](docs/phase4_5/PHASE_4_5_TRAINING_INFERENCE_COMPATIBILITY.md) · [Flood experiments](docs/phase4_5/PHASE_4_5_FLOOD_MODEL_EXPERIMENTS.md) · [Independent validation](docs/phase4_5/PHASE_4_5_INDEPENDENT_FLOOD_VALIDATION.md) · [Promotion criteria](docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_CRITERIA.md) · [Promotion decision](docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_DECISION.md) · [Weather data](docs/phase4_5/PHASE_4_5_WEATHER_DATA_VALIDATION.md) · [Weather results](docs/phase4_5/PHASE_4_5_WEATHER_FORECASTING_RESULTS.md) · [Heatwave](docs/phase4_5/PHASE_4_5_HEATWAVE_VALIDATION.md) · [Wildfire](docs/phase4_5/PHASE_4_5_WILDFIRE_VALIDATION.md) · [Capability matrix](docs/phase4_5/PHASE_4_5_SCIENTIFIC_CAPABILITY_MATRIX.md) · [Jobs](docs/phase4_5/PHASE_4_5_JOB_RELIABILITY.md) · [Performance](docs/phase4_5/PHASE_4_5_PERFORMANCE_BENCHMARKS.md) · [Security](docs/phase4_5/PHASE_4_5_SECURITY_REGRESSION.md) · [Deployment](docs/phase4_5/PHASE_4_5_DEPLOYMENT_GUIDE.md) · [Hosting](docs/phase4_5/PHASE_4_5_COMMERCIAL_HOSTING_ANALYSIS.md) · [Tests](docs/phase4_5/PHASE_4_5_TEST_RESULTS.md) · [Limitations](docs/phase4_5/PHASE_4_5_KNOWN_LIMITATIONS.md) · [Verdict](docs/phase4_5/PHASE_4_5_FINAL_VERDICT.md) · [Engineering log](docs/phase4_5/PHASE_4_5_ENGINEERING_LOG.md) · [Traceability](docs/phase4_5/REQUIREMENTS_TRACEABILITY.md) · [Phase 5 plan](docs/phase4_5/PHASE_5_UPDATED_EXECUTION_PLAN.md)

**Phase 4.6 (UI/UX):** [Audit](docs/phase4_6/UI_UX_INITIAL_AUDIT.md) · [Information architecture](docs/phase4_6/INFORMATION_ARCHITECTURE.md) · [Design system](docs/phase4_6/DESIGN_SYSTEM.md) · [Components](docs/phase4_6/COMPONENT_LIBRARY.md) · [Route migration](docs/phase4_6/ROUTE_MIGRATION_MATRIX.md) · [Workflows](docs/phase4_6/USER_WORKFLOW_DESIGN.md) · [Accessibility](docs/phase4_6/ACCESSIBILITY_REPORT.md) · [Responsive](docs/phase4_6/RESPONSIVE_DESIGN_REPORT.md) · [Performance](docs/phase4_6/PERFORMANCE_COMPARISON.md) · [Regression](docs/phase4_6/UI_REGRESSION_TEST_RESULTS.md) · [Verdict](docs/phase4_6/UI_UX_FINAL_VERDICT.md) · screenshots: [before](docs/phase4_6/screenshots/before) / [after](docs/phase4_6/screenshots/after)

## Known limitations
- v0.4.6 has not been deployed by the development environment; deploy, apply the upgrade SQL and run `tests/e2e/prod_smoke.mjs` ([guide](docs/phase4_5/PHASE_4_5_DEPLOYMENT_GUIDE.md)).
- The API's flood default is the weakest evaluated method (IoU 0.30, over-maps water); no compatible better model exists yet ([decision](docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_DECISION.md)).
- No scientific provider was reachable from the build environment; live behaviour must be confirmed with the diagnostic and demonstration scripts.
- Analysis jobs run in the API process (no always-on worker on free hosting). Infrastructure monitoring runs on demand or from an external scheduler you configure; continuous 24/7 monitoring is not claimed.
- Land cover, surface water and coastline sources are not integrated yet ([all Phase 3 limitations](docs/phase3/PHASE_3_KNOWN_LIMITATIONS.md)).
- Phase 4 real-data evaluation covers the Sen1Floods11 event holdout (GRD chips); IMERG/SMAP/MODIS/Landsat are not integrated; Open-Meteo free APIs are non-commercial ([all Phase 4 limitations](docs/phase4/PHASE_4_KNOWN_LIMITATIONS.md)).
- Open-Meteo's free API is non-commercial; see [licensing](docs/phase2/PHASE_2_DATA_LICENSING.md).
- Free tiers: Supabase pauses idle projects; Render free API cold-starts (~1 min); Vercel Hobby is non-commercial only.
- No CSP or MFA UI yet (Phase 8).
- Scientific engines are `experimental`, not `validated`; see [validation](docs/validation.md).

All outputs are advisory and must be reviewed by qualified professionals before operational use.
