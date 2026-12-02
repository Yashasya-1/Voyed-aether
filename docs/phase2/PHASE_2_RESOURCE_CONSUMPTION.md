# Phase 2 — Resource Consumption

Measured on 2026-12-02 in the build workspace (Linux x86-64, CPU only). Network-bound timings, such as upstream latency or COG range-read time, **could not be measured** because the scientific providers were unreachable. They are listed as unknown, not estimated.

| Measurement | Value | How |
|---|---|---|
| API process RSS, idle, Phase 2 stack loaded | **~170 MB** (Phase 1: ~104 MB) | `ps` on running uvicorn after e2e |
| Next.js server RSS, idle | ~170 MB | `ps` on `next start` |
| `/v1/sources` latency (local, no upstream) | ~1 ms | curl ×3 |
| Engines: imports (rasterio, numpy, engines) | ~53 MB | `ru_maxrss` |
| **Largest permitted raster job** (4 M pixels/band, 3 bands → NDVI + NDWI + reproject + GeoTIFF + PNG), local files | **1.5 s CPU, peak 265 MB RSS** | synthetic 2000×2000 uint16 GeoTIFFs (timing excludes network reads) |
| Raster unit tests peak | 270 MB | pytest `ru_maxrss` |
| Next.js production build peak | 1.0 GB (incremental), ~1.6 GB (cold, Phase 1 measurement) | `ru_maxrss` of children |
| Engines + worker test suite | 4.4 s | pytest |
| API test suite | 6.1 s | pytest |

## Bounded by design

| Resource | Bound | Setting |
|---|---|---|
| Concurrent jobs per API process | 2 | `MAX_CONCURRENT_JOBS` |
| Active jobs per user | 2 | `MAX_ACTIVE_JOBS_PER_USER` |
| Job wall-clock | 180 s | `JOB_TIMEOUT_SECONDS` |
| Raster pixels per band | 4,000,000 | `raster.MAX_PIXELS` |
| Sentinel-2 AOI | 0.04 deg² | request validation |
| Raster disk cache | 500 MB, 24 h TTL | `RASTER_CACHE_*` |
| HTTP response cache | 64 MB / 256 entries | `HTTP_CACHE_MAX_MB` |
| Grid layer | 100 points | API |
| Response series | 3,000–5,000 points | API |
| Inbound requests | 120/min/user | `RATE_LIMIT_PER_MINUTE` |

## Fit to targets

- **Local laptop (i5-1235U, 8 GB, no GPU):** fits comfortably. API, web and two concurrent max-size raster jobs come to under 1 GB.
- **Render free web service (512 MB RAM per Render's pricing page — re-check):** an idle API at ~170 MB plus **two** concurrent max-size raster jobs (~2 × 210 MB of working set) could exceed 512 MB. **Set `MAX_CONCURRENT_JOBS=1` on the free instance.** One job fits, at about 435 MB worst case. This is an inference from the measurements above and has not been tested on Render.
- **Supabase free:** database 500 MB and storage 1 GB. With the retention defaults, ingestion logs (around 0.5 KB per request) and job results (bounded series) stay well inside the limit at prototype volume. Sentinel-2 outputs of about 2–20 MB per job should go to the 1 GB bucket with 14-day expiry. Copying outputs to Storage is planned for Phase 3; they currently stay in the API's local cache.
- **Upstream quotas:** Open-Meteo under 10k/day (shared across all users, so the 30-minute cache matters); FIRMS per-key per 10 min; CelesTrak at most one download per group per 2 h (enforced via cache).
