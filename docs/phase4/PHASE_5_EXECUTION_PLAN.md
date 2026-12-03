# Phase 5 — Execution Plan (Space-environment intelligence for orbital assets)

Roadmap position: Phase 5 extends Phase 3 orbital profiles with space-environment and drag intelligence. It starts by closing Phase 4 validation.

## Stage 0 — Close Phase 2–4 validation (blocking)

| Task | Exit criterion |
|---|---|
| Run "Scientific demonstrations (live data)" | Phase 2 A–F, Phase 3 A–H, Phase 4 A–J reports attached |
| Commit `experiments/runs` from the workflow; regenerate catalogue, cards, upgrade SQL | registry shows event-holdout metrics; ATM-001 support table |
| Re-grade Phase 4 verdicts from the new evidence | verdict document updated |
| Kerala 2018 / Assam 2022 FLD-001 runs vs Copernicus EMS | qualitative + quantitative comparison documented |

## Stage 1 — Phase 4 debt

1. Separate job worker (or a queue table polled by a small worker) so jobs survive API restarts.
2. HAND computed automatically inside `flood_detection` from Copernicus DEM; WorldCover exclusion of built-up/bare classes as an option.
3. Model initialisation time for NWP (direct NOAA/ECMWF open data or Open-Meteo metadata) so lead times are exact.
4. Historical date-range mode for heatwave and drought case studies.
5. Raster overlays draped on the globe with opacity and legend.

## Stage 2 — Phase 5 scope

| Engine | Content | Validation |
|---|---|---|
| AETHER-ORB-002 decay/lifetime | numerical propagation with NRLMSIS density driven by observed and forecast F10.7/Ap; uncertainty from driver forecast errors | historical decays of catalogued objects (TLE-derived) |
| AETHER-SPW-002 radiation environment | AE9/AP9 or IRENE (if licence permits), SAA exposure along orbits | comparison with published dose maps |
| AETHER-SPW-003 geomagnetic storm forecasting post-processing | Kp/Dst forecast evaluation vs NOAA SWPC products | lead-time skill vs persistence (same protocol as ATM-001) |
| Spacecraft threshold monitoring | THR-001 on orbital variables (density, Kp, proton flux) | software + historical storm replay |

## Constraints carried forward

CPU only; no unsupported probabilities; official warnings prevail; exposure ≠ damage; every model in the registry with evidence-based status.
