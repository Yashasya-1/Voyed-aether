# Scientific development roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| **0 — Architecture** ✅ | Requirements, source verification (SWPC, CelesTrak), stack, database design, MVP, hosting limits | This repository's docs |
| **1 — Foundation** ✅ | Monorepo, Supabase Auth, protected routes, RLS tenant isolation, shell & navigation, Mission Control, Cesium globe, FastAPI, admin basics | Test report: all executable acceptance tests pass |
| **2 — Live data** (partly started) | DSCOVR solar wind & IMF, GOES X-ray/protons, SDO imagery, GFS point forecasts; ingestion jobs writing `environmental_observations` with provenance; charts; freshness UI everywhere | Each source verified and documented; ingestion monitored in System Health |
| **3 — Registry** | Asset editing, boundaries (PostGIS polygons), specifications, vulnerabilities, satellite profiles with element-set linking, CSV import | CRUD tests + RLS tests for each table |
| **4 — Earth engines** | Region-selection workspace; atmospheric hazard; Sentinel-1 flood extent; FIRMS proximity; historical events | Validation per docs/validation.md with baselines |
| **5 — Space engines** | Solar activity analysis; geomagnetic events with Dst; preliminary drag with user-supplied mass/area/Cd; storm–satellite correlation | Backtests on historical storms (e.g. May 2024) |
| **6 — Risk intelligence** | Exposure, vulnerability, ordinal risk with abstention; alert generation; provider-independent AI assistant restricted to engine outputs | docs/risk-methodology.md satisfied; no unvalidated probabilities |
| **7 — Validation & reporting** | Benchmarks, model-performance dashboards, PDF reports stored per organisation, analysis history | Reports reproducible from stored inputs |
| **8 — Commercial readiness** | Security audit (CSP, rate limits, MFA), performance, enterprise API, organisation management, monitoring, subscription architecture | External review |

## Immediate next steps (Phase 2)
1. Confirm CelesTrak and SWPC responses from the deployed API (Data Sources page → set verified dates).
2. Add SWPC solar-wind (plasma + mag) products with the same envelope + tests.
3. Scheduled ingestion (worker job type `ingest.swpc`) writing `environmental_observations`.
4. Space Weather page: solar wind speed/density, Bz, and G/S/R scale panels.
5. GFS point-forecast endpoint with explicit `forecast` class and model-run time.
