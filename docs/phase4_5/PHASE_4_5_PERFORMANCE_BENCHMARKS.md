# Phase 4.5 — Performance Benchmarks

Measurements taken in this build environment on 3 Dec 2026, unless another source is stated. No production numbers are included, because production could not be measured from here.

## API

| Measure | Value | Method |
|---|---|---|
| Idle RSS after start-up | **≈ 152 MB** (155,436 kB) | `ps` on `uvicorn app.main:app`, v0.4.6 |
| RSS after 100 health requests | ≈ 153 MB | same |
| RSS with every engine library imported (sklearn, skops, rasterio) | 202 MB | Phase 4 resource report: scientific libraries load on first use, so they are not included in the idle figure |
| Worker memory ceiling | 380 MB (stops claiming above) | `WORKER_MAX_RSS_MB` |
| Flood job peak (2,000 × 2,000 px cap, incl. polygonisation) | 396 MB | Phase 4 resource report |
| HAND/TWI job peak (1 M cells cap) | ≈ 400 MB | Phase 4 resource report |
| Sen1Floods11 holdout experiment peak (runner) | 451 MB, 14 min, 4 vCPU | GitHub Actions run `20261203T033734Z` |
| Render free instance | 512 MB, 0.1 CPU; cold start ≈ 1 min | Render documentation |

The API fits the free instance at idle. Heavy raster jobs approach its limit, which is why the worker ceiling exists. For production use, a 2 GB instance is recommended.

## Web (client JavaScript per route, gzip)

| Route | v0.4.5-core | v0.4.6 | Change |
|---|---|---|---|
| Landing after sign-in (`/dashboard` → `/overview`) | 366 KB | **173 KB** | −53 % (charts moved to client panels loaded on demand) |
| Login | 150 KB | 150 KB | 0 |
| Flood workspace | 167 KB | 178 KB | +11 KB (app shell: command palette, status) |
| Infrastructure | 165 KB | 176 KB | +11 KB |
| Advanced analysis | 361 KB | 371 KB | +10 KB |

CesiumJS is loaded lazily on both versions and is excluded. Data: `docs/phase4_6/data/js_bundle_comparison.json`.

## Server response (local production build, fake auth, providers blocked)

Navigation to each workspace took 50–530 ms in headless Chrome (`ui_phase46_report.json`, `loadMs`). These figures are indicative only: they exclude network latency and Render cold starts.

## Database

Every query used by the new pages is indexed on `organisation_id` / `queued_at` / `created_at`, or reads with a limit. The asset map uses the GiST-indexed `assets_in_bbox`.
