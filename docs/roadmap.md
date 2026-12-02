# Scientific development roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| **0 — Architecture** ✅ | Requirements, source verification (SWPC, CelesTrak), stack, database design, MVP, hosting limits | This repository's docs |
| **1 — Foundation** ✅ | Monorepo, Supabase Auth, protected routes, RLS tenant isolation, shell & navigation, Mission Control, Cesium globe, FastAPI, admin basics | Test report: all executable acceptance tests pass |
| **2 — Live data** ✅ implemented, ⏳ real-data validation pending | DSCOVR solar wind & IMF, GOES X-ray/protons, SDO imagery, GFS point forecasts; ingestion jobs writing `environmental_observations` with provenance; charts; freshness UI everywhere | Each source verified and documented; ingestion monitored in System Health |
| **3 — Registry** | Asset editing, boundaries (PostGIS polygons), specifications, vulnerabilities, satellite profiles with element-set linking, CSV import | CRUD tests + RLS tests for each table |
| **4 — Earth engines** | Region-selection workspace; atmospheric hazard; Sentinel-1 flood extent; FIRMS proximity; historical events | Validation per docs/validation.md with baselines |
| **5 — Space engines** | Solar activity analysis; geomagnetic events with Dst; preliminary drag with user-supplied mass/area/Cd; storm–satellite correlation | Backtests on historical storms (e.g. May 2024) |
| **6 — Risk intelligence** | Exposure, vulnerability, ordinal risk with abstention; alert generation; provider-independent AI assistant restricted to engine outputs | docs/risk-methodology.md satisfied; no unvalidated probabilities |
| **7 — Validation & reporting** | Benchmarks, model-performance dashboards, PDF reports stored per organisation, analysis history | Reports reproducible from stored inputs |
| **8 — Commercial readiness** | Security audit (CSP, rate limits, MFA), performance, enterprise API, organisation management, monitoring, subscription architecture | External review |

## Immediate next steps
See [Phase 3 execution plan](phase2/PHASE_3_EXECUTION_PLAN.md): first run the connectivity diagnostic and the
real-data demonstrations (Stage 0), then close Phase 2 debt, then the Infrastructure Registry.
