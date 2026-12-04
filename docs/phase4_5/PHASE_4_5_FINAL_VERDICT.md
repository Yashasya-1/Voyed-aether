# Phase 4.5 — Final Verdict

Assessed independently of Phase 4.6 on 3 Dec 2026, from the evidence in this directory.

* **A** — implemented and validated within the explicitly tested scope.
* **B** — implemented, but requires further validation or resources.
* **C** — partially implemented, with significant unresolved limitations.
* **D** — not implemented, or technically blocked.

| Area | Grade | Evidence |
|---|---|---|
| Production deployment | **C** | Web and API are live at v0.4.1; the sign-in page was verified. Environment links, the v0.4.6 deploy and the smoke test are owner actions not yet done. |
| Authentication | **B** | e2e auth suite passes (invalid credentials, no enumeration, remember-me, sign-out revocation). Production auth is not verified from here. |
| Database configuration | **B** | Upgrade SQL verified from v0.3.0, v0.4.0 and v0.4.5-core; RLS 125/125. Not yet applied to the production project. |
| Flood preprocessing | **B** | Versioned specification, source specs, compatibility gate with tests. The RTC-domain experiment is implemented but not executed. |
| Flood detection performance | **B** | Reproduced exactly (0.566). LOEO over 11 events: best learned 0.47 vs operational baseline 0.27; learned wins 11/11; all methods over-map water. |
| Independent flood validation | **C** | Event-level independent labels, but GRD chips only. The RTC run failed on a script bug (fixed); whole-scene and EMS comparisons are pending. |
| Production flood model | **C** | Runs the weakest evaluated method (disclosed). The correct decision under the pre-registered criteria is no promotion. |
| Atmospheric forecasting | **C** | Real-data evaluation done (4 stations). Raw GFS is worse than 24-h persistence for T and RH; MOS halves the raw error but does not beat persistence; wind MOS is not better than climatology and degrades extremes. Nothing post-processed is deployed; the measured error is shown on results. |
| Heatwave intelligence | **B** | Against IMD 2024 observed spells: 7/7 observable spells flagged, day-level detection 0.41, false-alarm ratio 0.36, onset late by 0–9 days. Not fully independent; conservative (hourly maxima). |
| Wildfire intelligence | **C** | FWI reproduces the standard record. The MCD64A1 run failed on data access (HTTP 403, fixed); re-run needed. |
| Remaining Earth hazard engines | **C** | Software-tested only (DRT, CYC, CHG, FUS, PRD). Statuses say so. |
| Scientific model management | **A** (tested scope) | Registry, input schemas, pre-registered promotion, super-admin activation gated on all-pass evidence, single active model, rollback, audit (J14–J21; API tests). |
| Background job reliability | **A** (tested scope: local PostgreSQL) | Leases, heartbeats, recovery, explicit interruption, de-duplication, idempotent retries, privilege revocation (J01–J13; API tests). Production runs legacy mode until upgraded. |
| Frontend usability | **B** | Delivered by Phase 4.6. Automated accessibility and responsiveness pass; not yet tested with users. |
| Security | **A** (tested scope) | RLS 125/125, API security regression (36 cases), e2e isolation checks; one privilege leak found and fixed. |
| Computational feasibility | **B** | Idle API 152 MB; job peaks about 400 MB within a 380 MB claim guard on a 512 MB instance. A 2 GB instance is recommended. |
| Commercial deployment readiness | **C** | Non-commercial hosting and data plans in use; upgrade path and cost (about $70/month plus the Open-Meteo licence) documented. |

## Recommendation: **NO-GO for Phase 5 today, becoming CONDITIONAL GO once two owner actions pass**

The codebase and its safeguards are ready. What is missing is evidence that can only be produced outside this build environment:

1. **Deploy v0.4.6 and verify production.** Apply the upgrade SQL, set the environment links, push, and run `tests/e2e/prod_smoke.mjs` until every check passes. This resolves Demonstrations A and B and unblocks the durable jobs in production.
2. **Re-run the `phase45` scientific workflow once more and import its artifact.** The first run (4 Dec 2026) produced the weather, heatwave and GRD flood results. The RTC flood stage and the wildfire check failed on two script bugs (now fixed), and four weather stations timed out (retries added). The re-run completes Demonstrations E and I and the promotion evaluation C2–C8.

Once both are done and reviewed, Phase 5 may begin as a **CONDITIONAL GO**, tracking these non-critical items: the weak production flood baseline (if no candidate passes), commercial plans, whole-scene flood evaluation, and the weather observation source after August 2025.
