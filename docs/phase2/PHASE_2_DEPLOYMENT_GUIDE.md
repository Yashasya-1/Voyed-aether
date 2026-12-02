# Phase 2 — Deployment Guide

Phase 1's [deployment.md](../deployment.md) still applies (Supabase, Render API, Vercel web). This page lists only what Phase 2 adds. Nothing has been deployed by the build session. Every step below must be checked on your own accounts.

## 1. Database upgrade (existing Supabase project)

1. Supabase → **SQL Editor** → New query → paste all of `database/supabase_phase2_upgrade.sql` → **Run**. It is idempotent, so running it again is harmless.
2. Check that these return rows: `select * from public.data_retention_policies;` and `select name from public.scientific_models;` (expect AETHER-ENV-001, AETHER-SW-001, eo-spectral-indices).
3. Storage → check that the private bucket `scientific-rasters` exists. If your project blocks SQL bucket creation, create it manually as **private**.
4. Optional retention: enable the `pg_cron` extension and schedule
   `select cron.schedule('aether-retention', '17 3 * * *', $$select public.apply_retention()$$);`

## 2. Network allow-list (outbound HTTPS 443 from the API host, and from any sandbox used for validation)

| Domain | Provider / purpose | Credentials |
|---|---|---|
| `services.swpc.noaa.gov` | NOAA SWPC: Kp, solar wind, IMF, GOES X-ray/protons, flares, alerts, scales | none |
| `kp.gfz.de` | GFZ definitive Kp | none |
| `wdc.kugi.kyoto-u.ac.jp` | WDC Kyoto Dst | none |
| `sdo.gsfc.nasa.gov` | SDO latest solar images | none |
| `celestrak.org` | GP orbital elements | none (observe the usage policy) |
| `api.open-meteo.com` | GFS/ECMWF/best-match forecasts | none (non-commercial free tier) |
| `archive-api.open-meteo.com` | ERA5 archive | none (non-commercial) |
| `geocoding-api.open-meteo.com` | Place search | none (non-commercial) |
| `power.larc.nasa.gov` | NASA POWER daily climatology | none |
| `earth-search.aws.element84.com` | Sentinel-2 STAC search | none |
| `sentinel-cogs.s3.us-west-2.amazonaws.com` | Sentinel-2 COG pixels (range reads) | none |
| `firms.modaps.eosdis.nasa.gov` | FIRMS active fires | **`FIRMS_MAP_KEY`**: free, request by email on the FIRMS API page |
| `urs.earthdata.nasa.gov`, `gpm1.gesdisc.eosdis.nasa.gov`, `data.lpdaac.earthdatacloud.nasa.gov` | *Future*: GPM, MODIS, VIIRS | free Earthdata Login account plus token (not used yet) |
| `*.supabase.co` | your Supabase project (already needed in Phase 1) | anon or service key |

For a wildcard rule, these suffixes cover the list: `swpc.noaa.gov`, `gfz.de`, `kyoto-u.ac.jp`, `nasa.gov`, `celestrak.org`, `open-meteo.com`, `element84.com`, `amazonaws.com`. A domain-by-domain list is tighter and is the recommended option.

## 3. API environment (Render → Environment)

New variables, all optional with safe defaults (see `services/api/.env.example`):

| Variable | Default | Notes |
|---|---|---|
| `SUPABASE_SERVICE_ROLE_KEY` | — | **Required for analysis jobs and ingestion logging.** Server-only; never put it in Vercel or the browser. |
| `FIRMS_MAP_KEY` | — | Enables wildfire layers. Without it the API returns `credentials_missing`. |
| `MAX_CONCURRENT_JOBS` / `MAX_ACTIVE_JOBS_PER_USER` / `JOB_TIMEOUT_SECONDS` | 2 / 2 / 180 | CPU-only bounds |
| `RASTER_CACHE_DIR` / `_MAX_MB` / `_TTL_HOURS` | tmp / 500 / 24 | On Render free the disk is ephemeral. Outputs survive until restart; durable copies need Supabase Storage (Phase 3). |
| `HTTP_CACHE_MAX_MB` | 64 | In-memory response cache |
| `RATE_LIMIT_PER_MINUTE` | 120 | Per user |
| `UPSTREAM_USER_AGENT` | — | Put a real contact address. CelesTrak and NOAA ask for one. |

Python dependencies grew (rasterio, xarray, h5py, cfgrib/eccodes, scikit-learn). The Docker image installs the binary wheels, so no system GDAL is needed. Rebuild the Render service after pulling.

## 4. Web (Vercel)

No new variables. Redeploy.

## 5. Verify after deploying (requires network)

```bash
# from any machine with network access and Python 3.11+
pip install -r services/api/requirements.txt && pip install -e "engines[geo,ml]"
python scripts/check_connectivity.py                 # table of every endpoint; add --json for a file
FIRMS_MAP_KEY=... python scripts/check_connectivity.py   # include FIRMS
python scripts/run_demonstrations.py                 # demos A–F → docs/phase2/demonstrations/<UTC>/report.md
```
In the app: **Administration → Data sources** shows each source as *unverified* until it is first used, then *operational*, *degraded* or *failing* with the last error. **Space → Space weather** should show L1 data younger than 30 minutes.

## 6. Free-tier realities

- Render free sleeps after about 15 minutes. An analysis job running when the service sleeps or restarts is lost and marked failed on the next start. Restarting also resets in-memory source status.
- No background scheduler. Data is fetched on demand only.
- Open-Meteo and Vercel Hobby are non-commercial. See `PHASE_2_DATA_LICENSING.md`.
