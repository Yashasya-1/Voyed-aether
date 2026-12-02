# Phase 3 — Resource Consumption

Measured 2026-12-02 in the build workspace (x86-64, CPU only). Upstream network latency could not be measured because the providers are blocked here; it is excluded from the timings.

| Workflow | Time | Peak RSS | How measured |
|---|---|---|---|
| Import of the full API stack (Phase 3 engines incl. shapely, pymsis, rasterio) | — | **144 MB** | `ru_maxrss` after `import app.main` (Phase 2: ~170 MB with a running server) |
| AETHER-EXP-E01: 25 sampling points × 8 variables × 120 hourly values + 10 thresholds (THR-001) | **20 ms** | 150 MB | synthetic series |
| AETHER-EXP-S01: 1,993 SGP4 samples + 200 NRLMSIS 2.0 evaluations + drag + sensitivity | **141 ms** | 104 MB | synthetic OMM |
| Demonstration E (4 NRLMSIS scenarios + sensitivity) | < 1 s | — | runner |
| Phase 3 API test suite against a real PostgreSQL cluster (26 tests) | 6.3 s | — | pytest |
| Throwaway PostgreSQL + all migrations + seeds (test harness) | ~4 s | ~60 MB (postgres) | harness |
| Next.js production build | ~2 min (cold) | ~1.6 GB (Phase 2 measurement) | — |

## Storage per record (measured through the API against PostgreSQL)

| Record | Size (JSON text) | Note |
|---|---|---|
| Monitoring exposure record (compacted) | **14.5 KB** | summary, thresholds, explanation, variable summaries; no hourly series or per-point data |
| User-initiated exposure record | **62 KB** | includes hourly worst-case series for charts |
| Orbital assessment | ~110 KB | timeline capped at 600 samples |
| Asset + 20 parameters + thresholds | < 10 KB | — |

PostgreSQL compresses large JSONB values (TOAST, pglz), so on-disk sizes are typically smaller. This was not measured on Supabase.

## Free-tier capacity (inference from the measurements)

| Scenario | Estimate |
|---|---|
| Supabase Free (500 MB database): 50 assets monitored every 6 h | 200 monitoring records/day × 14.5 KB ≈ 2.9 MB/day → ~174 MB at the 60-day retention default, plus executions (90 d) and events. Fits, if `apply_retention()` is scheduled (pg_cron). |
| Same, with hourly monitoring | ~17 MB/day → exceeds 500 MB within a month **unless retention is shortened**. Hourly intervals are allowed but not recommended on the free tier. |
| Open-Meteo free API (< 10,000 calls/day, non-commercial) | One call per asset assessment (multi-point), plus one elevation call. 50 assets × 4/day ≈ 400 calls/day. Fits; the 30-minute cache removes repeats. |
| Render Free (512 MB RAM) | API ~144 MB idle. Exposure and orbital workflows add < 10 MB. Raster jobs (Phase 2) remain the memory driver, so keep `MAX_CONCURRENT_JOBS=1`. |
| Laptop (i5-1235U, 8 GB) | Comfortable: the full stack plus a local PostgreSQL < 1.5 GB. |

## Bounded by design

| Bound | Limit |
|---|---|
| Sampling points per asset | 25 |
| Import | 5 MB / 1,000 features / 20,000 vertices per feature |
| Map query | bbox 400 deg², 2,000 features |
| Orbital window | ≤ 7 days and ≤ 2,000 samples |
| NRLMSIS evaluations | ≤ 200 per assessment |
| Monitoring batch | 10 per scheduler call |
| Monitoring interval | ≥ 60 min |
| Alerts | deduplicated |
| Requests | 120/min per user |
