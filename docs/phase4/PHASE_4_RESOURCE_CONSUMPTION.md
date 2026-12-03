# Phase 4 — Resource Consumption

Measured 2026-12-03 in the build workspace (2 vCPU x86-64, 8 GB RAM, no GPU). Network latency excluded (upstreams blocked).

| Workload | Time | Peak RSS | Notes |
|---|---|---|---|
| API import (all routers, sklearn, skops) | — | 202 MB | Phase 3: 144 MB |
| FLD-001 detection, 2,000 × 2,000 px (job pixel cap) | 6.6 s | 368 MB | Lee filter + GMM tiles + Otsu |
| FLD-001 polygonisation of the above | < 1 s | 396 MB | |
| FLD-002 HAND/TWI, 0.09 / 0.36 / 1.0 M cells | 0.5 / 2.0 / 5.8 s | ≈ 400 MB | 1 M = job cap |
| Sen1Floods11 sample experiment (threshold + optical + 3 ML models + figures) | 4.6 s total | 325 MB | ML training ≈ 2 s (4,000 px/class) |
| Offline full-mode pipeline test (15 synthetic chips) | ≈ 3 s | — | |
| ATM-001 offline pipeline test (3 stations × 2 years) | ≈ 6 s | — | |
| Phase 4 API test suite (real PostgreSQL) | 15.8 s (all 108 API tests) | — | |

## Storage

| Item | Size |
|---|---|
| Experiment run (sample) incl. plots | ≈ 0.6 MB |
| Sen1Floods11 sample chip (S1 + S2 + label) | 13 MB (cached outside the repo) |
| Full Sen1Floods11 S1 + labels + JRC | ≈ 1 GB download (GitHub runner only) |
| Hazard event + up to 2,000 geometries | tens of KB – a few MB per job |
| Job raster files (GeoTIFF/PNG) | ≤ a few MB, cache cleaned by the Phase 2 policy |

## API usage per job

flood_detection: 2 STAC searches + 1–3 SAS tokens + 1–3 windowed COG reads (+ JRC). atmospheric_forecast: 1 Open-Meteo call. heatwave: 2 POWER + 1 Open-Meteo. wildfire: 1 FIRMS + 1 Open-Meteo. drought: 1 POWER (45 years daily). cyclone: 1 IBTrACS file (cached 6 h).

## Deployment fit

* Render Free (512 MB): the API idles at ≈ 200 MB and a flood or HAND job peaks at ≈ 400 MB → keep `MAX_CONCURRENT_JOBS=1`; Earth AI raster jobs on the free tier are near the limit. A 1 GB instance is recommended for regular use.
* Laptop (i5-1235U, 8 GB): comfortable.
* Training: the classical models train in seconds on CPU. Additional hardware needed only for future deep segmentation (U-Net/SegFormer on Sen1Floods11): one 16–24 GB GPU for days, or free notebook GPUs for experiments — not required by the core application.
