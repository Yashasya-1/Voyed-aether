# Phase 4.5 — Heatwave Validation (HTW-001)

**Run:** `experiments/runs/20261203T164123Z_htw001_validation` (GitHub Actions, 3 Dec 2026; 80 s). It was re-summarised offline with the quality filter added afterwards (`--resummarise`); the raw per-station results are unchanged.

## Design

* **Engine input:** station daily Tmax, taken as the maximum of the NOAA ISD-Lite hourly reports, with 1991–2020 normals from the same station.
* **Reference:** heatwave spells that IMD's 2024 press releases state as **observed**, by meteorological sub-division. Each spell's source URL is in the run config.
* **Period:** 1 April – 15 June 2024.
* **Stations:** 10. VIBK failed (no ISD history).

## Quality filter (headline set)

A station is included if it has at least 20 years of normals (the engine's own requirement) and at least 80 % of season days observed.
* **Excluded:** VIDP (19 normal years) and VIAG (70 of 76 season days missing).
* **Included:** 7 stations (VIJP, VIJO, VAAH, VABP, VEBS, VECC, VEPT).

## Results

| Measure | Quality-filtered (7 stations) | All evaluated (9) |
|---|---|---|
| IMD spells with station data, flagged on ≥ 1 day | **7 / 7** | 8 / 9 |
| … flagged as a run of ≥ 2 days | **6 / 7** | 7 / 9 |
| Spells with no station data (unobservable) | 1 (West Rajasthan, 8 May) | 1 (+ VIAG) |
| Day-level probability of detection | **0.41** (34 of 82 reference days) | 0.40 |
| Day-level false-alarm ratio | **0.36** (19 of 53 flagged days) | 0.40 |
| Runs of ≥ 2 days outside any documented spell | 3, all at Patna (VEPT) | 3 |

| Station | Sub-division | Detected / reference days | Onset error (days) | Season Tmax (°C) |
|---|---|---|---|---|
| VIJO | West Rajasthan | 8 / 12 | +1 | 46.8 |
| VECC | Gangetic West Bengal | 8 / 16 | +2 | 44.0 |
| VEPT | Bihar | 5 / 7 | 0 | 43.0 |
| VEBS | Odisha | 5 / 18 | +7 | 43.4 |
| VAAH | Gujarat Region | 4 / 13 | +7 | 46.2 |
| VIJP | East Rajasthan | 3 / 12 | +9 | 46.0 |
| VABP | West Madhya Pradesh | 1 / 10 | +9 | 45.0 |

## Interpretation

* **The engine finds the episodes, but it under-counts their days.** Every observable spell was flagged at least once. Fewer than half of the declared days met the criteria at the single station, and onsets came late by up to 9 days. Two reasons are expected:
  * hourly maxima under-read the thermometer Tmax (by an amount not measured here), which matters near the 40 °C and +4.5 °C thresholds;
  * IMD declares a sub-division when **any two** of its stations meet the criteria, so a single station is expected to miss some days.
* **False alarms** come mostly from Patna. There, three ≥ 2-day runs (including 7–15 June) fall outside the spells we transcribed. This may be a gap in our reference list rather than a false detection; it has not been checked against IMD's June bulletins.
* **Not independent:** IMD declarations and ISD-Lite share station reports. This is a test of the **implementation of the IMD criteria**, not an independent measure of heat occurrence.

## Status

Scientific status **Evaluated**. The results are reported with their limitations. Official IMD declarations always prevail. Per-station figures: `plots/htw001_<ICAO>.png`.
