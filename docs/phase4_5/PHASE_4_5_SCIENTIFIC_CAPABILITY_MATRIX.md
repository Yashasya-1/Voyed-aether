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
| AETHER-FLD-001 | Flood detection (S1 SAR) | **Evaluated** | Available (baseline method) | Built-in split-based Otsu | LOEO, 11 events (GRD): baseline IoU 0.27 (over-maps 2.6×) vs best learned 0.47 (11/11 events, over-maps 1.6×); not deployable (RTC re-run needed) |
| AETHER-FLD-002 | Flood susceptibility (HAND/TWI) + GloFAS context | Not validated | Available | — | Synthetic terrain tests |
| AETHER-ATM-001 | Extreme-weather indicators, forecast exposure | **Evaluated** | Available (raw NWP) | — | 4 stations, Apr–Aug 2025: raw GFS worse than 24-h persistence for T and RH; MOS not deployed |
| AETHER-HTW-001 | Heatwave (IMD criteria, heat index, wet-bulb) | **Evaluated** | Available | — | IMD 2024 spells: 7/7 observable spells flagged; day-level detection 0.41, false-alarm ratio 0.36 |
| AETHER-FIR-001 | Wildfire clustering, tracking, FWI | Evaluation pending | Needs FIRMS key | — | FWI standard record; MCD64A1 run failed (HTTP 403, fixed), re-run pending |
| AETHER-DRT-001 | SPI / SPEI | Not validated | Available | — | Standardisation tests, FAO-56 example |
| AETHER-CYC-001 | Historical cyclone tracks and proximity | Not validated | Available | — | Parsing, interpolation and proximity tests |
| AETHER-CHG-001 | Vegetation change | Not validated | Experimental | — | Synthetic tests |
| AETHER-FUS-001 | Multimodal fusion | Not validated | Available | — | Tests; real S1+S2 demonstration |
| AETHER-PRD-001 | Probabilistic framework | Not validated | Framework only (no probabilities issued) | — | Analytical checks |

Space weather (AETHER-SW-001) uses official NOAA SWPC scales and established indices (Kp, Dst). Its classifications reproduce the official scale definitions. It is an implementation of those definitions, not a forecast model.

Source of truth: `services/api/app/routers/earth_ai.py::ENGINES`, plus the live `model_deployments` table.
