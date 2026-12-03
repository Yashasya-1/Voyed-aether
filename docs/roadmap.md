# Scientific development roadmap

| Phase | Scope | Exit criteria |
|---|---|---|
| **0 — Architecture** ✅ | Requirements, source verification (SWPC, CelesTrak), stack, database design, MVP, hosting limits | This repository's docs |
| **1 — Foundation** ✅ | Monorepo, Supabase Auth, protected routes, RLS tenant isolation, shell & navigation, Mission Control, Cesium globe, FastAPI, admin basics | Test report: all executable acceptance tests pass |
| **2 — Live data** ✅ implemented, ⏳ real-data validation pending | DSCOVR solar wind & IMF, GOES X-ray/protons, SDO imagery, GFS point forecasts; ingestion jobs writing `environmental_observations` with provenance; charts; freshness UI everywhere | Each source verified and documented; ingestion monitored in System Health |
| **3 — Infrastructure intelligence** ✅ implemented, ⏳ real-data validation pending | Registry with geometry, import, provenance-tracked parameters, spacecraft with element sets; GEO-001, EXP-E01, EXP-S01, drag, THR-001, monitoring and alerts | CRUD + RLS tests per table (done); live demos A–H (pending) |
| **4 — Earth AI** ✅ implemented, ⏳ real-data validation partial | FLD-001/002, ATM-001, FUS-001, PRD-001, HTW/FIR/DRT/CYC/CHG engines, model registry, experiment framework, forecast workspace, hazard exposure | 1 real flood chip evaluated; event holdout and ATM-001 experiments pending (Actions) |
| **5 — Space engines** | Solar activity analysis; geomagnetic events with Dst; preliminary drag with user-supplied mass/area/Cd; storm–satellite correlation | Backtests on historical storms (e.g. May 2024) |
| **6 — Risk intelligence** | Exposure, vulnerability, ordinal risk with abstention; alert generation; provider-independent AI assistant restricted to engine outputs | docs/risk-methodology.md satisfied; no unvalidated probabilities |
| **7 — Validation & reporting** | Benchmarks, model-performance dashboards, PDF reports stored per organisation, analysis history | Reports reproducible from stored inputs |
| **8 — Commercial readiness** | Security audit (CSP, rate limits, MFA), performance, enterprise API, organisation management, monitoring, subscription architecture | External review |

## Immediate next steps
Phase 4 (Earth AI) is implemented — see the [Phase 4 verdict](phase4/PHASE_4_FINAL_VERDICT.md). Next: the [Phase 5 execution plan](phase4/PHASE_5_EXECUTION_PLAN.md).
First run the "Scientific demonstrations (live data)" workflow and apply `database/supabase_upgrade_to_v0_4_6.sql` (Stage 0; see docs/phase4_5/PHASE_5_UPDATED_EXECUTION_PLAN.md).
