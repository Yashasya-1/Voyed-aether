# Phase 2 — Scientific Validation

> **Status: NOT YET SCIENTIFICALLY VALIDATED.** The real-data demonstrations A–F have been implemented and run, but every provider was unreachable from the build environment (agent proxy 403). Result of the run on 2026-12-02: A–F **BLOCKED** (`docs/phase2/demonstrations/20261202T105736Z/report.md`). Phase 2 will be marked scientifically validated only after `scripts/run_demonstrations.py` passes on a networked machine and this document is updated with that report.

Software tests (below, and in `PHASE_2_TEST_RESULTS.md`) show the code does what the methods say. They do not show the methods agree with the real world, so they are kept separate here.

## 1. What has been validated, and with what evidence

| Item | Evidence | Kind |
|---|---|---|
| SGP4 implementation | Vallado et al. (2006), case 00005: TEME position reproduced to < 1 mm | Published reference values (real) |
| NOAA R/S/G scale thresholds | Unit tests at exact boundaries; values checked against the SWPC NOAA Space Weather Scales page | Official specification |
| May 2024 storm classification | SW-001 run on **transcribed real GFZ definitive Kp** (24 values, 10–12 May 2024) gives **G5**, Kp max 9.0. NOAA SWPC officially reported G5 conditions on 10 May 2024, the first since October 2003 | Historical record. Transcribed, not live-fetched |
| Kyoto Dst parser | Run on a **transcribed real excerpt** of provisional Dst May 2024: minimum −406 nT on 11 May (hour 02–03 UT). Published final-index value is −412 nT (03 UT); the difference is expected between provisional and final | Historical record. Transcribed |
| Unit conversions, dynamic pressure | Closed-form checks | Arithmetic |
| NDVI/NDWI arithmetic, SCL masking, STAC scale/offset | Synthetic rasters with known answers | Software test only |
| ENV-001 detectors | Synthetic series with known events, abstention and leakage tests | Software test only |

## 2. Pending real-data demonstrations (`scripts/run_demonstrations.py`)

| Demo | What it checks against the real world | Pass criteria |
|---|---|---|
| A — Atmosphere, India | GFS fields at Jabalpur, New Delhi, Mumbai and Chennai, plus a 4×4 regional sample. Cross-check of ERA5 (Open-Meteo) and MERRA-2 (POWER) daily Tmax, Delhi, May 2024 | Physical ranges; UTC timestamps; model/forecast labels; ERA5 vs MERRA-2 MAE < 3 °C |
| B — Sentinel-2 | Latest scene with < 15 % cloud over a ~10 × 10 km Jabalpur AOI → NDVI/NDWI | Bounds within ±0.01° of the request; NDVI in [−1, 1]; valid pixels > 0; SCL applied |
| C — Current space weather | SWPC L1/GOES/Kp/alerts through SW-001 | Physical ranges; L1 data age < 30 min; correct kind/status labels |
| D — May 2024 storm | Live GFZ definitive Kp and Kyoto Dst through SW-001 | G5; Kp max 9.0; Dst min ≤ −350 nT; transcribed fixture equals live values |
| E — Orbits | ISS, Hubble, CARTOSAT-3, INSAT-3DR | Skyfield and sgp4 agree < 1 m; altitude within perigee–apogee; \|lat\| ≤ inclination; elements < 7 days old |
| F — Delhi heatwave 2024 | POWER May–June 2024 against a 1991–2020 reference, through ENV-001, compared with IMD-reported heatwave conditions (NW India from 16 May; Safdarjung 46.8 °C on 29 May) | Extreme-heat detection overlapping 16–31 May. Precision/recall for four methods, marked *indicative* (approximate labels) |

Every demonstration records PASS, FAIL or BLOCKED with the exact blocker. A blocked provider is never replaced with fixtures. The script exits non-zero unless all six pass.

## 3. Assumptions to keep in view

- Grid-cell reanalysis is not station data. Absolute thresholds (IMD 40/45 °C) are reported as flags, not official declarations.
- Demo F's truth labels are approximate (a regional statement, not station dates). Its scores show plausibility, not skill.
- SWPC Kp is an estimate and GFZ definitive Kp is the official index. They can differ in value and timing.
- SDO images are display browse products and are not used quantitatively.
- No infrastructure-impact or safety conclusion is drawn from any of these results.

## 4. To complete validation (your machine)

```bash
python scripts/check_connectivity.py --json > connectivity.json   # every endpoint OK (FIRMS optional)
python scripts/run_demonstrations.py                               # writes docs/phase2/demonstrations/<UTC>/
```
Then attach `report.md` and `results.json` to this document and update `PHASE_2_FINAL_VERDICT.md`.
