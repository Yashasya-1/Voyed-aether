# Phase 5 — Updated Execution Plan

Supersedes `docs/phase4/PHASE_5_EXECUTION_PLAN.md`. The scope of Phase 5 (space-environment intelligence for orbital assets) is unchanged; its entry conditions are now explicit.

## Stage 0 — Entry conditions (blocking)

| # | Task | Exit criterion |
|---|---|---|
| 0.1 | Deploy v0.4.6 (upgrade SQL, environment links, push) | `prod_smoke.mjs` passes every check |
| 0.2 | Run "Scientific demonstrations (live data)", suite `phase45`; commit `experiments/runs/*` | FLD-001 v2 `promotion.json`; ATM, HTW and FIR `metrics.json` present |
| 0.3 | Regenerate the Phase 4.5 result documents from those artifacts and re-grade the verdicts | Verdict table updated with numbers |
| 0.4 | If an RTC candidate passes C1–C8, activate it (super-admin) and re-run the smoke test | `model_deployments` shows it active; flood results record it |

## Stage 1 — Carried-over debt (do alongside Phase 5)

1. Whole-scene FLD-001 evaluation on Planetary Computer RTC for Sen1Floods11 events, plus the Kerala 2018 / Assam 2022 EMS comparisons.
2. A weather observation source after August 2025 (GHCNh); repeat the ATM-001 protocol on 2025–2026.
3. Bring hazard-engine runs onto the durable queue and the standard results page (today they are interactive only).
4. Server-side report rendering (PDF) and a report for every hazard run.
5. Alert delivery channels (email/webhook) with an external scheduler for monitoring — never presented as continuous unless it is.
6. Commercial hosting switch (Vercel Pro, Render Standard, Supabase Pro, Open-Meteo licence), when the owner decides.

## Stage 2 — Phase 5 scope (unchanged)

| Engine | Content | Validation |
|---|---|---|
| AETHER-ORB-002 decay/lifetime | Numerical propagation with NRLMSIS density driven by observed and forecast F10.7/Ap; uncertainty from errors in the driver forecasts | Historical decays of catalogued objects |
| AETHER-SPW-002 radiation environment | AE9/AP9 or IRENE (licence permitting); SAA exposure along orbits | Published dose maps |
| AETHER-SPW-003 geomagnetic storm forecast evaluation | Kp/Dst forecasts vs NOAA SWPC products | Lead-time skill vs persistence (ATM-001 protocol) |
| Spacecraft threshold monitoring | THR-001 on orbital variables | Historical storm replay |

Every Phase 5 engine will use the Phase 4.5 machinery: an input schema, pre-registered promotion criteria, the deployment gate, and a capability status shown in Research → Capabilities.
