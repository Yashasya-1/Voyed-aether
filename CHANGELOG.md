# Changelog

All notable changes to Voyed Aether. Format: [Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.

## [0.4.8] — 2026-12-04 — First live Phase 4.5 scientific results

### Added
- Imported the `phase45` live run (`experiments/runs/20261203T16*`):
  - **ATM-001** station verification (4 stations, test Apr–Aug 2025): raw GFS is less accurate than 24-h persistence for temperature and humidity; MOS roughly halves the raw error but does not beat persistence; wind MOS meets the rule but is no better than climatology and is worse on strong winds. Not deployed.
  - **HTW-001** vs IMD 2024 observed spells: 7/7 observable spells flagged; day-level detection 0.41, false-alarm ratio 0.36.
  - **FLD-001** reproduction (0.5658, exact) and 11-event LOEO in the GRD domain: learned 0.47 vs API baseline 0.27, better in 11/11 events; all methods over-map water.
- Timing-alignment diagnostic in the weather experiment; quality-filtered heatwave summary (`--resummarise`).

### Changed
- ATM-001 and HTW-001 scientific status → **Evaluated**. The ATM-001 result limitations now state the measured point error. Engine evidence updated. API version 0.4.8.

### Fixed
- **API deploy on Render failed with `libexpat.so.1: cannot open shared object file`.** rasterio ≥ 1.5 wheels link against the system libexpat, which `python:3.12-slim` does not include. The Dockerfile now installs `libexpat1` and checks the native libraries at build time. A new CI job (`api-image`) builds and starts the exact Render image on every push.
- FLD-001 v2 RTC stage: Sen1Floods11 dates `YYYY/MM/DD` were not parsed (0 chips retrieved).
- Planetary Computer assets are now signed per blob (MODIS read failed with HTTP 403).
- Weather experiment retries stations on network timeouts.

### Scientific decisions
- Still **no flood model promoted** (`promotion.all_pass = false`; RTC evidence missing). The GRD evidence also predicts a C5 area-bias failure at the fixed 0.5 threshold.
- **No weather post-processing deployed.**

## [0.4.7] — 2026-12-03 — High-resolution maps

### Changed
- Every map (Overview, Earth workspace, Infrastructure map, asset registration) now uses high-resolution tiled basemaps instead of the low-detail bundled Natural Earth image. A switcher offers **Satellite + labels** (default: Sentinel-2 cloudless 2024, 10 m, with place names, borders and roads), **Satellite**, **Streets** (OpenStreetMap, building-block detail), **Terrain**, **Night lights** (NASA Black Marble) and **Offline**. The choice is remembered per browser.
- The globe renders at device-pixel resolution with anti-aliasing and refines tiles sooner (it was rendering at CSS-pixel resolution, which blurs on high-DPI screens).
- The map legend can be folded away, and starts folded on small maps.

### Notes
- Tiles come from EOX::Maps (no key). Sentinel-2 cloudless 2018+ is CC BY-NC-SA 4.0 (non-commercial); the OSM-based layers need OpenStreetMap and EOX attribution. Attribution is always shown on the map. Commercial use needs an EOX licence (see the hosting analysis).
- If the tile service cannot be reached (no tile at all loads), the map switches to the bundled offline basemap and says so.

## [0.4.6] — 2026-12-03 — Phase 4.5 (scientific consolidation) + Phase 4.6 (UI/UX redesign)

### Added
- **Durable job queue** in PostgreSQL: leases, heartbeats, recovery, explicit "Interrupted" failure, active-job de-duplication (409 with the existing id), idempotent retries, memory guard; legacy fallback reported as `jobs.mode`.
- **Model deployment**: `model_deployments`, `model_promotion_decisions`, `activate_model` / `rollback_model` (super-admin only, requires a decision with all criteria passing, audited); `GET /v1/earth-ai/deployments`; activation and rollback endpoints.
- **Sentinel-1 preprocessing specification** (`aether-s1-prep/1`), model `input_schema`, `check_compatibility`. Flood results record `model_info` (baseline, active deployment, applied, reasons).
- Pre-registered FLD-001 promotion criteria C1–C8; `fld001_v2.py` (RTC domain, LOEO, promotion); ATM-001 four variables with ridge/RF; HTW-001 vs IMD 2024 spells; FIR-001 vs MCD64A1.
- Engine `scientific_status` / `operational_status`.
- **New interface**: nine workspaces; app shell with breadcrumbs, Ctrl/Cmd+K command palette, service status, UTC clock and alerts bell; light/dark/system theme; standard/research view; reduce-motion preference.
- New pages: Overview, Earth map workspace (controls · globe · inspector), Space summary, Analysis landing, six-step wizard, standard results page `/analysis/[id]`, printable report `/reports/[id]`, Alerts (active, history, events, notification settings), Research (capability matrix, validation & experiments, datasets, methodology), Settings → Preferences.
- Shared states (loading, empty, error, cold start, job states); `ScientificDetails` / `ScientificInfo` transparency components.
- `tests/e2e/ui_phase46.mjs` UI regression gate (axe-core WCAG 2.2 AA, 3 viewports, keyboard, theme, results/report sections); `tests/e2e/prod_smoke.mjs` (owner-run, read-only).
- Documentation: 25 Phase 4.5 documents and 11 Phase 4.6 documents; before/after screenshots.

### Changed
- 16 legacy routes redirect permanently (e.g. `/dashboard` → `/overview`, `/administration/*` → `/settings/*`). The default after sign-in is `/overview`.
- Asset tabs relabelled (Environmental exposure, Conditions & forecasts, Engineering specifications, History, Evidence).
- Colour tokens adjusted for WCAG AA; filled buttons use `accent-strong`.
- Upgrade SQL is now `database/supabase_upgrade_to_v0_4_6.sql` (replaces the Phase 4.5 file).
- API version 0.4.6.

### Fixed
- Infrastructure overview map always failed (bbox limit 400 deg² < requested 1,600 deg²); limit 3,600 deg² in API and migration 0009.
- Worker-only queue functions were executable by signed-in users through a blanket grant (revoked).
- The weather experiment's unseen-station comparison was always empty.
- Model artefacts were not found when the engines were installed as a package.

### Scientific decisions
- **No flood model promoted.** The GRD-trained logistic model (test IoU 0.566) is incompatible with the RTC input the API reads (C2/C8 not met). The API keeps the split-based baseline (IoU 0.300), and this is disclosed.
- ATM, HTW and FIR real-data evaluations await the `phase45` live workflow run; no numbers are reported until then.

## [0.4.1] — 2026-12-03 — Phase 4 live-data results

### Added
- Sen1Floods11 event-holdout run (446 chips, GitHub Actions) committed with a coverage-aware re-analysis; `PHASE_4_EVENT_HOLDOUT_RESULTS.md`; 72 event-holdout evaluations in the catalogue seed; bundled logistic-regression artefact (JSON, SHA-256).
- `fld001_sen1floods11.py --resummarise RUN_DIR` recomputes metrics and selection from stored per-chip counts.
- Connectivity check covers Open-Meteo Previous Runs, NOAA NODD ISD-Lite and the Sen1Floods11 bucket.

### Changed
- FLD-001 selection rule: a default method must map ≥ 90 % of validation chips; abstaining methods are compared on the same chips. The original rule picked a method that abstained on 83 % of test chips (disclosed in the results).
- Six FLD-001 models are now `scientifically_evaluated`; verdicts re-graded (flood validation B; atmospheric D pending re-run).
- e2e harness blocks upstream providers deterministically (`E2E_LIVE_UPSTREAMS=1` to opt out).

### Fixed
- NOAA ISD-Lite downloads: NCEI retired direct download (301); now read from `noaa-isd-pds` on AWS with NCEI as fallback.
- Demonstrations workflow wrote an empty `connectivity.json` (`--json` without a path).
- Catalogue builder resolved model artefacts from the CI runner's absolute path.
- ATM-001 default periods end at ISD's last update (24 Aug 2025); a year absent on NODD whose NCEI path only redirects is treated as absent, while redirect-only answers still raise.
- Second live run (`20261203T050717Z_fld001_full`) reproduced the event-holdout results exactly with the corrected selection rule.

## [0.4.0] — 2026-12-03 — Phase 4: Earth AI and environmental hazard intelligence (real-data validation partial)

### Added
- `aether_engines.earth_ai`: metrics (categorical, continuous, probabilistic, block bootstrap), datasets (SHA-256 versions, cards, group/temporal/spatial-block splits with leakage checks), model registry (evidence-based statuses, JSON/skops artefacts, pickle refused), experiments (config, seed, hardware, timings, RSS).
- Engines: FLD-001 flood detection, FLD-002 HAND/TWI screening + GloFAS context, ATM-001 indicators + post-processing, FUS-001 fusion, PRD-001 forecast records/abstention/calibration/GEV, HTW-001, FIR-001 (clustering, tracking, FWI), DRT-001 (SPI, SPEI), CYC-001 (IBTrACS), CHG-001, hazard exposure, deterministic explanations.
- Adapters: Planetary Computer STAC (S1 RTC, JRC GSW, Cop-DEM, WorldCover), GloFAS (Open-Meteo Flood API), IBTrACS, Open-Meteo raw fields; research datasets (Sen1Floods11 sample/GCS, NOAA ISD-Lite, Open-Meteo Previous Runs).
- Experiments: `fld001_sen1floods11.py` (real sample chip executed; event holdout ready), `atm001_postprocessing.py`; `run_phase4_demonstrations.py` (A–J).
- Database: migration 0007, policies 0130, generated seed 0004 (21 models, datasets, real evaluations), 29 RLS tests, `hazards_for_asset()`, retention for Phase 4 tables; `supabase_upgrade_to_phase4.sql`; `scripts/verify-upgrade.sh`.
- API 0.4.0: `/v1/earth-ai/*` (engines, models, evaluations, datasets, experiments, case studies, analyses, cancel, hazard events + export, asset hazards, configurations); 10 Earth AI job types.
- Web: Earth AI overview, flood, extreme weather, heatwave, wildfire, cyclone, drought, change detection, forecast workspace, historical events, model registry, model performance.
- Docs: 31 Phase 4 documents, model cards, dataset cards, figures, traceability.

### Changed
- Demonstrations workflow runs the Phase 4 demos and experiments (timeout 5 h); CI runs the Phase 4 RLS suite.
- Migration 0006 retention constraint is `NOT VALID` so earlier migrations re-apply cleanly.

### Fixed (found during Phase 4)
- Bimodality test (threshold-split Ashman D is always > 2) replaced by a Gaussian-mixture fit.
- FWI ISI double factor; forecast-exposure unit mismatch.

## [0.3.0] — 2026-12-02 — Phase 3: terrestrial and orbital infrastructure intelligence (real-data validation pending)

### Added
- Infrastructure classification: 39 asset types in groups A–E, with parameter catalogues and provenance vocabulary (`aether_engines.infrastructure`).
- Engines:
  - AETHER-GEO-001: geodesy, buffers, overlap, sampling, spatial index, raster sampling, zonal statistics, Horn slope, DEM terrain.
  - Geospatial import for CSV, GeoJSON, KML/KMZ and GeoPackage, with size and vertex limits, defusedxml and escaped identifiers.
  - AETHER-EXP-E01 (terrestrial exposure) and AETHER-EXP-S01 (orbital exposure, with NRLMSIS 2.0 via pymsis).
  - Drag foundation; THR-001 thresholds; exposure-only vulnerability framework; deterministic explanations.
- Ingest:
  - Open-Meteo multi-point forecast and Copernicus DEM elevation;
  - GFZ Ap/F10.7/SN indices;
  - CelesTrak empty-result handling.
- Database:
  - migration 0006, policies 0120, seed 0003 (generated from code);
  - 29 Phase 3 RLS tests;
  - `register_asset()` (atomic, security invoker), `assets_in_bbox()`, audit trigger, alert deduplication index, retention extended;
  - `supabase_upgrade_to_phase3.sql` (includes the Phase 2 upgrade).
- API 0.3.0:
  - 32 `/v1/infrastructure` operations: assets, parameters, spacecraft, thresholds, groups, import, exposure, history, monitoring, alerts, compare, export;
  - the `monitoring/run-due` scheduler endpoint (shared secret).
- Web:
  - `/infrastructure` overview with a clustered globe;
  - terrestrial and orbital lists, the 7-step registration wizard (draw/search/upload geometry), and the 10-tab asset page;
  - groups, monitoring, alerts and compare pages.
- Tests: 49 engine, 26 API (against real PostgreSQL through a PostgREST-compatible shim), 9 web and 33 e2e checks, plus a browser script.
- `scripts/run_phase3_demonstrations.py` (demos A–H); `.github/workflows/demonstrations.yml` runs the Phase 2 and Phase 3 demos with live data on GitHub runners.
- 24 Phase 3 documents in `docs/phase3/`, plus the requirements traceability matrix.

### Changed
- `/infrastructure/asset-registry` redirects to `/infrastructure/terrestrial`; the Phase 1 form was removed.
- Navigation has 35 items. CI installs PostGIS and runs the Phase 3 RLS suite.

### Fixed
- The web bridge was missing `v1/geocode`, which broke globe place search through the UI (Phase 2).

## [0.2.0] — 2026-12-02 — Phase 2: live scientific data integration (offline-tested; real-data validation pending)

### Added
- `engines/aether_ingest`: standard observation model (ObservationKind, IndexStatus, canonical units, UTC enforcement),
  bounded HTTP client (timeouts, retries/backoff, Retry-After, per-host pacing, TTL LRU cache, serve-stale with warning,
  credential redaction, ingestion log) and 9 adapters: NOAA SWPC, GFZ Kp, WDC Kyoto Dst, NASA SDO, CelesTrak,
  Open-Meteo (GFS/ECMWF/ERA5/geocoding), NASA POWER, NASA FIRMS, Earth Search Sentinel-2.
- Engines: AETHER-SW-001 v0.2.0 (official NOAA R/S/G scales, high-speed wind, southward Bz, Dst summary),
  AETHER-ENV-001 v0.2.0 (seasonal-percentile heat with IMD flag, heavy rain with IMD categories, wind, pressure,
  Theil–Sen/Kendall trend, abstention), method comparison, raster engine (GeoTIFF/COG/NetCDF/GRIB/HDF5/Zarr,
  clip/reproject/resample, SCL masking, NDVI, NDWI-McFeeters), SGP4 orbital parameters.
- API (0.2.0): space weather, solar imagery, atmosphere point/grid, fires, Sentinel-2 search, orbital catalogue,
  geocoding, data-source status/refresh/limits, analysis workspace (submit, list, get, save/rename, CSV/JSON download,
  raster files) with bounded in-process execution and start-up recovery of interrupted jobs; per-user rate limiting.
- Web: rebuilt Space Weather dashboard, Solar Observatory, Atmospheric Analysis, Satellite Observations, Wildfire
  Intelligence, Scientific Workspace, Data-source monitor, orbital catalogue search; globe weather/fire layers,
  region selection, geocoded search, legend, opacity, freshness.
- Database: migration 0005, policies 0110, seed 0002, 15 Phase 2 RLS tests, `supabase_phase2_upgrade.sql` for
  existing projects, retention function, `scientific-rasters` bucket.
- `scripts/check_connectivity.py` (endpoint diagnostic) and `scripts/run_demonstrations.py` (demos A–F on live data).
- 18 Phase 2 documents in `docs/phase2/`.

### Changed
- Phase 1 RLS policies now grant Data API privileges explicitly (new Supabase projects no longer auto-grant).
- `analysis_jobs` updates restricted to `title` and `saved` by column grant.

### Known gaps
- Real-data demonstrations A–F were BLOCKED in the build environment (no network); Phase 2 is not scientifically
  validated. See `docs/phase2/PHASE_2_FINAL_VERDICT.md` and `PHASE_2_KNOWN_LIMITATIONS.md`.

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
