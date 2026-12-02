# Phase 2 — Anomaly Detection

Two engines, both deterministic, versioned, and registered in `scientific_models` / `model_versions` (seed `0002_phase2_catalogue.sql`):

| Engine | Version | Domain | Detail |
|---|---|---|---|
| AETHER-ENV-001 | 0.2.0 | Atmospheric / environmental at a point | `PHASE_2_ATMOSPHERIC_ENGINE.md` §2 |
| AETHER-SW-001 | 0.2.0 | Geospace (global) | `PHASE_2_SPACE_WEATHER_ENGINE.md` §3 |

## Design rules (applied in code and tests)

1. **Threshold-based and explainable.** Every detection carries the method string, numeric thresholds, the measured values that crossed them, the data sources and their kinds, and caveats.
2. **No confidence percentages.** Outputs are levels (G1–G5, IMD categories, "intense-storm driver") or "insufficient reference". A probability would require calibration against labelled outcomes that Phase 2 does not have.
3. **Abstain rather than guess.** < 10 reference years → `insufficient_reference`; missing inputs → listed in `inputs_missing`, never treated as "no event".
4. **Seasonal, leakage-free baselines.** ±7-day windows; analysis year excluded from the reference.
5. **No infrastructure safety judgments.** Impacts are limited to NOAA's published general scale descriptions (SW) and caveated physical descriptions (ENV). Asset-level risk scoring remains the Phase 1 placeholder, explicitly labelled as not validated.
6. **Machine-learning only as a comparator.** Isolation Forest is used in `compare_methods` to benchmark against threshold methods; it does not drive production detections.

## Storage

Detections from analysis jobs are written by the service role to `environmental_detections` (org-scoped; `organisation_id` null for global space-weather events) with `engine`, `engine_version`, `event_type`, `level`, period, `method`, `thresholds`, `measurements`, `data_quality`, `sources`, `caveats`. Users can read only their organisation's detections and global ones (RLS tests P02, P08, P11).

## Evaluation status

| Engine | Unit tests | Historical reproduction | Real-data evaluation |
|---|---|---|---|
| SW-001 | 25 pass | May 2024 G5 reproduced from transcribed GFZ definitive Kp | **Pending** — Demo C/D live |
| ENV-001 | 12 pass | — | **Pending** — Demo F (Delhi May–June 2024) |

Software tests prove the code implements the documented method; they are **not** scientific validation.
