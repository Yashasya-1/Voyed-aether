# Architecture

## Processing chain

```
Scientific data sources ─▶ Acquisition (engines/aether_ingest: adapters + bounded HTTP client; Phase 1 routes still use services/api/app/upstream.py)
  ─▶ Validation (engine parsers reject, never repair) ─▶ Preprocessing ─▶ Scientific analysis (engines/aether_engines)
  ─▶ Infrastructure exposure modelling (Phase 6) ─▶ Risk assessment (Phase 6)
  ─▶ Database (Supabase Postgres + PostGIS, RLS) ─▶ API (FastAPI) ─▶ Web dashboard (Next.js)
```

## Components

| Component | Path | Responsibility |
|---|---|---|
| Web | `apps/web` | Next.js 16 App Router UI. Supabase SSR auth (cookies), `proxy.ts` session refresh and route protection, server-side role checks, same-origin bridge `/api/aether/*` to the API. |
| API | `services/api` | FastAPI. Verifies Supabase JWTs (JWKS or legacy HS256), forwards the **user's** token to the Supabase Data API so RLS applies, exposes science endpoints wrapped in a provenance envelope, performs the one service-role action (invitations). |
| Ingestion | `engines/aether_ingest` | Phase 2. Source adapters → standard `Observation`/`DataBundle` with provenance, kind, units, freshness. See `docs/phase2/PHASE_2_DATA_INGESTION_ARCHITECTURE.md`. |
| Engines | `engines/aether_engines` | Pure, network-free scientific code: Kp/G-scale, R/S scales, AETHER-SW-001, AETHER-ENV-001, raster/spectral indices, SGP4 propagation and orbital parameters. |
| In-process jobs | `services/api/app/jobs.py` | Phase 2. Bounded executor (semaphore, per-user cap, timeout) for atmospheric, space-weather history and Sentinel-2 jobs on hosts without a worker. |
| Worker | `services/scientific-engine` | Claims `analysis_jobs` with `FOR UPDATE SKIP LOCKED`, runs handlers, records results with data class and limitations. Can run on any CPU/GPU host. |
| Database | `database/` | Migrations, RLS policies, seeds, SQL tests. |

## The provenance envelope

Every science endpoint returns:

```json
{ "status": "fresh|stale|unavailable", "data_class": "observed|forecast|historical|simulated|derived",
  "data": … | null, "valid_time": "…", "provenance": { "source_id", "provider", "url", "retrieved_at", "licence" },
  "methodology": "…", "model": {"id","version"}, "limitations": [ … ], "warnings": [ … ], "error": "…" }
```

When an upstream fails and no previous good value exists, `data` is `null` and HTTP 503 is returned.
When a previous good value exists, it is served with `status: "stale"`, its **original** retrieval
time, and a warning. No code path generates substitute values.

## Authentication & authorisation layers

1. `proxy.ts` — refreshes cookies, verifies the session with `getClaims()`, redirects anonymous users.
2. Server components — `requireModuleAccess()` checks the role against the navigation table and
   redirects to `/forbidden`. Navigation is filtered with the same table.
3. API — verifies the JWT (issuer, audience, expiry, signature) and re-checks roles for admin actions.
4. Postgres RLS — the final authority. Even a bug in layers 1–3 cannot expose another tenant's rows,
   because every query runs as the end user (`authenticated` role with `auth.uid()`).

## Why the scientific backend is separate

Vercel functions are short-lived and memory-limited; SGP4 batches, raster processing (Phase 4) and
model inference must not run there. The API is a portable Docker image, and heavy work moves to the
job queue + worker, which can later run on dedicated CPU/GPU machines without changing the web app.

## Phase 2 data flow

```
 Browser ──▶ Next.js /api/aether/* (allow-listed methods/paths, user JWT)
                 │
                 ▼
 FastAPI ── science_v2 routes ──▶ aether_ingest adapters ──▶ NOAA SWPC · GFZ · Kyoto · SDO · CelesTrak
    │                              (HttpClient: cache,       Open-Meteo · NASA POWER · FIRMS · Earth Search/S3
    │                               retry, pacing, log) ──▶ ingestion_runs (service role)
    ├── analyses routes ──▶ jobs.py (bounded) ──▶ engines (ENV-001, SW-001, raster)
    │                                   └──▶ analysis_results, environmental_detections (service role)
    └── user reads via Supabase Data API with the user's token (RLS)
```

The envelope gained `kind` (direct observation / satellite-derived / model output / forecast / reanalysis /
derived index / simulated) and `index_status` (real-time estimate / provisional / definitive) per value.

## Phase 3 infrastructure intelligence

```mermaid
flowchart LR
  U[Browser] -->|/api/aether/v1/infrastructure/*| B[Next.js bridge<br/>allow-list, 5 MB, user JWT]
  B --> R[FastAPI infrastructure router]
  R -->|user token, RLS| DB[(Supabase Postgres + PostGIS)]
  R --> S[infra_service]
  S --> GEO[AETHER-GEO-001<br/>geodesy, sampling, terrain]
  S --> E01[AETHER-EXP-E01]
  S --> S01[AETHER-EXP-S01 + drag]
  E01 --> OM[Open-Meteo forecast / DEM] & POW[NASA POWER] & FIRMS[NASA FIRMS]
  S01 --> CT[CelesTrak] & GFZ[GFZ Kp/Ap/F10.7] & MSIS[NRLMSIS 2.0 local]
  E01 & S01 --> THR[THR-001] --> VUL[Vulnerability: exposure-only] --> EXP[Explanation]
  S -->|service role, after access check| DB
  CRON[External scheduler<br/>optional] -->|X-Aether-Cron-Secret| R
```

### Scientific processing (terrestrial)

```mermaid
flowchart TD
  G[Asset geometry] --> P[Sampling points ≤ 25<br/>points, line vertices + interpolation, polygon centroid + grid]
  P --> F[Multi-point forecast<br/>one request]
  F --> D[Deduplicate grid cells] --> W[Worst-case series per variable]
  W --> T{THR-001<br/>freshness, units, duration, gaps}
  T -->|within / approaching / exceeded / insufficient| X[Exposure record + explanation]
  P --> Z[DEM elevation → terrain gradient]
  Z --> X
  RW[Runway heading] --> C[Head/crosswind components] --> X
```

### Scientific processing (orbital)

```mermaid
flowchart TD
  O[Latest element set] --> A{Age ≤ 7 days?}
  A -->|warn| P
  A --> P[SGP4 timeline ≤ 2000 samples]
  P --> C[Orbit class LEO/MEO/GEO/HEO]
  P --> M{Altitude < 1000 km?}
  M -->|yes| N[NRLMSIS 2.0 ρ<br/>GFZ drivers or labelled scenario]
  N --> DR{mass, area, C_d known?}
  DR -->|yes| DG[Preliminary drag + sensitivity + uncertainty]
  DR -->|no| AB[Abstain: list missing]
  P --> SW[Kp / Ap context — general, not location-specific]
```


## Phase 4 Earth AI

```mermaid
flowchart LR
  U[Browser: Earth AI pages / Forecast workspace] -->|/api/aether/v1/earth-ai/*| B[Next.js bridge allow-list]
  B --> R[FastAPI earth_ai router<br/>validation, limits, roles]
  R -->|user token, RLS| J[(analysis_jobs)]
  R --> X[Bounded in-process executor<br/>time limit, semaphore, cancel]
  X --> H[earth_ai_service handlers]
  H --> PC[Planetary Computer STAC<br/>S1 RTC · JRC GSW · Cop-DEM]
  H --> OM[Open-Meteo<br/>NWP · GloFAS]
  H --> PW[NASA POWER] & FI[NASA FIRMS] & IB[IBTrACS] & ES[Earth Search S2]
  H --> E[aether_engines.earth_ai<br/>FLD · ATM · FUS · PRD · HTW · FIR · DRT · CYC · CHG]
  E --> HX[hazard_exposure] --> EX[explain]
  H -->|service role, after RLS-checked job| DB[(hazard_events · hazard_geometries · forecast_records · exposure predictions)]
  REG[(model registry<br/>scientific_models · model_versions · evaluations)] --- R
  GH[GitHub Actions: experiments + demos] --> RUNS[experiments/runs] --> GEN[build_phase4_catalogue.py] --> REG
```

### FLD-001 processing

```mermaid
flowchart TD
  S[STAC search post-event S1 RTC] --> P{pre-event scene<br/>same relative orbit?}
  S --> RD[windowed COG read ≤ 4 M px] --> DB[dB] --> L[Lee 7×7]
  L --> T[64-px tiles → GMM Ashman D > 2] --> O{bimodal evidence?}
  O -->|no| AB[abstain]
  O -->|yes| TH[Otsu / KI threshold] --> W[water mask]
  P -->|yes| CD[log-ratio ≤ −3 dB & not water before → flood]
  P -->|no| JRC{JRC occurrence ≥ 75 %?} -->|yes| PERM[permanent] 
  JRC -->|no reference| SW[surface water, permanence unknown]
  W --> CD & JRC
  CD & PERM & SW --> V[polygons · geodesic areas · ±1 dB sensitivity] --> HX[asset exposure]
```

### Experiment pipeline (leakage-safe)

```mermaid
flowchart LR
  D[download + integrity check] --> V[dataset version SHA-256] --> SP[group / temporal split + embargo]
  SP --> TR[train] --> SEL[select on validation only] --> TE[test once] --> BS[block bootstrap CI]
  BS --> CARD[model card + safe artefact] --> REG[registry status from evidence]
```
