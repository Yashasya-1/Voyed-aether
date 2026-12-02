# Phase 3 — Initial Audit

Date: 2026-12-02 · Baseline: git tag **`v0.2.0`** (commit `0f8c156`, "Phase 2 (v0.2.0)…"). Phase 1 checkpoint `15ecf68` is kept as well. All Phase 3 work happens on top of `v0.2.0`. To roll back: `git checkout v0.2.0`.

The principle followed here: nothing was assumed to work because an earlier phase said it did. Each item below is backed by a test run or by direct observation.

## 1. Baseline verification (re-run at the start of Phase 3)

| Check | Result |
|---|---|
| `ruff check .` | pass |
| Engines + worker tests | 110 passed |
| API tests | 67 passed |
| RLS (PostgreSQL 16 + PostGIS) | 28/28 + 15/15; idempotent re-apply |
| Web lint, typecheck, vitest (31), production build | pass |
| End-to-end (real API + Next.js + Supabase test double) | 59/59 |

## 2. Phase 2 scientific validation status

- **Real-data demonstrations A–F:** BLOCKED in the build workspace, where the network proxy denies every scientific host. They have not yet been run on the user's machine, so Phase 2 remains **not scientifically validated**.
- **Observed on the user's laptop (screenshots, 2026-12-02 ~11:21 UTC):**
  - **live NOAA GOES X-ray flux** rendered, with two records rejected by validation and reported;
  - **live CelesTrak element sets** were propagated: epochs 2026-11-29 14:30 → 2026-12-01 21:49 UTC.
  - This is the first evidence that the SWPC and CelesTrak adapters parse real responses. It is not a formal validation.
- **Same session, two anomalies:**
  - The Kp panel and the system-status panel showed "Backend request timed out". These come from server-rendered requests to the Phase 1 legacy route `/v1/space-weather/kp`, made while the API was starting. The cause is not confirmed.
  - The data-source catalogue still listed Dst as "planned", meaning the Phase 2 upgrade SQL had not been applied to the live Supabase project.

## 3. Operational data providers

| Provider | Status evidence |
|---|---|
| NOAA SWPC (GOES X-ray) | live response rendered on the user's machine |
| CelesTrak GP | live response rendered on the user's machine |
| GFZ, Kyoto, SDO, Open-Meteo, NASA POWER, Earth Search, FIRMS | unverified live (blocked here; not yet reported from the user's machine) |

## 4. Pipelines, orbital code, security, database

- **Acquisition:** `engines/aether_ingest` adapters plus the bounded HTTP client. The Phase 1 legacy `upstream.py` is still used by `/v1/space-weather/kp` and `/v1/orbital/*` (technical debt; it may be related to the timeouts above).
- **Orbital:** SGP4 via `sgp4`/Skyfield. Vallado 2006 case 00005 is reproduced to < 1 mm. TEME→ITRS conversion neglects polar motion.
- **Auth and isolation:**
  - Supabase JWT checked in four layers (proxy, server components, API, RLS).
  - RLS on every table.
  - Asset tables (`infrastructure_assets`, `asset_specifications`, `asset_vulnerabilities`, `asset_incidents`, `satellite_profiles`) are organisation-scoped through `assets.read` and `assets.write`.
- **Migrations:** 0001–0005, policies 0100 and 0110, seeds 0001, 0002 and 0900 (dev only).

## 5. Incomplete modules relevant to Phase 3

| Existing | Gap |
|---|---|
| `infrastructure_assets` | point location plus multipolygon boundary only. No lines or bbox, no operational status, groups, priority or asset code |
| `asset_specifications` | key/value with a free-text `source`. No provenance vocabulary and no "unknown" representation |
| `satellite_profiles` | mass, area and Cd columns without provenance. No operator, orbit class or element history |
| `alerts` | no deduplication key, cooldown or link to thresholds. Nothing creates alerts automatically |
| Asset Registry UI | single form (point only), list and archive. No edit, import, groups, detail page or history |
| Navigation | "Terrestrial / Orbital Infrastructure" pages are `planned` placeholders |
| Risk | Phase 1 risk-methodology placeholder, explicitly not validated |

## 6. Remaining demonstration fixtures

- `engines/tests/fixtures/*SIMULATED*`: Open-Meteo, POWER, FIRMS, STAC, CelesTrak. These are used **only** by tests; no runtime path reads them.
- GFZ Kp and Kyoto Dst fixtures are transcribed real records.

## 7. Deployment limitations carried forward

- Render free tier: sleeps after 15 min, 512 MB RAM, ephemeral disk, no background workers.
- Vercel Hobby and the Open-Meteo free API are non-commercial.
- Supabase free tier: projects pause after a week idle; the default SMTP sends only to team members.
- No scheduler exists, so **continuous monitoring cannot be claimed**.

## 8. Technical debt and architectural weaknesses

1. Legacy upstream client (see §4).
2. Analysis jobs run in-process and do not survive restarts. They are now marked failed on start-up.
3. Source status lives only in process memory.
4. Sentinel-2 outputs are not uploaded to Storage.
5. Asset writes happen through Next.js server actions directly against Supabase. This bypasses the API, so validation logic is split between TypeScript and SQL.
   - **Phase 3 decision:** infrastructure CRUD moves to FastAPI. The API forwards the user's token, so RLS still governs every read and write, and validation, geometry parsing, import and provenance live in one tested place.
6. The Starlette TestClient deprecation warning is still present.

## 9. Phase 3 scope decision (recorded in `docs/decisions.md`)

- **Classification:** all five categories A–E (39 types, exactly as listed in the brief) are defined in the database with specification schemas and exposure variables.
- **Fully functional first subset:**
  - solar farm, wind farm, airport, bridge, highway, railway, substation, transmission line, data centre;
  - satellites (LEO, MEO, GEO, HEO) and space station.
- **Every other type:** can still be registered and evaluated for exposure, against a generic specification schema, and is labelled "generic schema".
