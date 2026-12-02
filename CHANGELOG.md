# Changelog

All notable changes to Voyed Aether. Format: [Keep a Changelog](https://keepachangelog.com/); versions follow SemVer.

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
