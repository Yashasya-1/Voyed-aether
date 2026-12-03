# Phase 4.5 — Scientific Capability Matrix

Two independent axes are shown on Research → Capabilities (`/research`) and returned by `GET /v1/earth-ai/engines`. **Scientific status** says how well the science is evidenced. **Operational status** says whether the capability runs in this deployment. A capability can be available and still not validated, and the UI shows that.

| Scientific status | Meaning |
|---|---|
| Validated | Met pre-registered criteria against an independent real-world reference |
| Evaluated | Measured against an independent reference; results published, including shortfalls |
| Evaluation pending | A real-data evaluation is designed and scheduled; no performance claim |
| Not validated | Software-tested only |

| Engine | Capability | Scientific | Operational | Model in use | Evidence |
|---|---|---|---|---|---|
| AETHER-FLD-001 | Flood detection (S1 SAR) | **Evaluated** | Available (baseline method) | Built-in split-based Otsu | Event holdout, 446 chips: baseline IoU 0.30 (over-maps 2.6×); GRD logistic 0.57, not deployable (domain mismatch) |
| AETHER-FLD-002 | Flood susceptibility (HAND/TWI) + GloFAS context | Not validated | Available | — | Synthetic terrain tests |
| AETHER-ATM-001 | Extreme-weather indicators, forecast exposure | Evaluation pending | Available (raw NWP) | — | Post-processing experiment fixed; live run pending |
| AETHER-HTW-001 | Heatwave (IMD criteria, heat index, wet-bulb) | Evaluation pending | Available | — | Formula checks; IMD 2024 comparison pending |
| AETHER-FIR-001 | Wildfire clustering, tracking, FWI | Evaluation pending | Needs FIRMS key | — | FWI standard record; MCD64A1 consistency pending |
| AETHER-DRT-001 | SPI / SPEI | Not validated | Available | — | Standardisation tests, FAO-56 example |
| AETHER-CYC-001 | Historical cyclone tracks and proximity | Not validated | Available | — | Parsing, interpolation and proximity tests |
| AETHER-CHG-001 | Vegetation change | Not validated | Experimental | — | Synthetic tests |
| AETHER-FUS-001 | Multimodal fusion | Not validated | Available | — | Tests; real S1+S2 demonstration |
| AETHER-PRD-001 | Probabilistic framework | Not validated | Framework only (no probabilities issued) | — | Analytical checks |

Space weather (AETHER-SW-001) uses official NOAA SWPC scales and established indices (Kp, Dst). Its classifications reproduce the official scale definitions. It is an implementation of those definitions, not a forecast model.

Source of truth: `services/api/app/routers/earth_ai.py::ENGINES`, plus the live `model_deployments` table.
