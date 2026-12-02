# Phase 2 — Atmospheric Engine

Code: `engines/aether_ingest/adapters/atmosphere.py` (Open-Meteo, NASA POWER), `engines/aether_engines/atmospheric/{stats,env001,validation}.py`. Tests: `test_ingest.py` (adapter parsing, units), `test_env001.py` (12).

## 1. Data paths

| Need | Source | Kind | Bounds |
|---|---|---|---|
| Point forecast / recent hours (GFS, ECMWF IFS, best-match) | Open-Meteo `/v1/forecast`, `/v1/gfs`, `/v1/ecmwf` | past = `model_output`, future = `forecast` | past ≤ 7 d, forecast ≤ 16 d |
| Regional field for the globe | Open-Meteo multi-point `current=` | `model_output` | ≤ 100 points, ≤ 2,500 deg² |
| Hourly historical | Open-Meteo archive (ERA5) | `reanalysis` | ≤ 93 days/request |
| Daily climatology & analysis | NASA POWER daily (MERRA-2 met; CERES radiation) | `reanalysis` / `satellite_derived` | 1981 → present |

POWER is the climatology source because it is free for commercial use and provides ≥ 30 years at a point in one request. Open-Meteo is used for model fields and as an independent ERA5 cross-check (non-commercial; see licensing).

Sources in the brief that are **not** integrated: NOAA NOMADS GFS GRIB direct (readers exist, ingestion deferred — Open-Meteo already exposes GFS), GPM IMERG (Earthdata), ECMWF CDS native, EUMETSAT, MOSDAC, GOES imagery. Reasons in the catalogue.

## 2. AETHER-ENV-001 v0.2.0 — detectors

All thresholds are seasonal and local: the reference distribution for day *d* is all reference-period values within ±7 calendar days of *d*, **excluding the analysis year** so the event cannot raise its own threshold.

| Event | Method | Reference |
|---|---|---|
| Extreme heat | Tmax > seasonal p90 for ≥ 3 consecutive days | Perkins & Alexander (2013) heatwave definition family |
| — India plains flag | Additionally reports days meeting IMD's criterion: Tmax ≥ 40 °C and departure ≥ 4.5 °C, or Tmax ≥ 45 °C | IMD heat-wave criteria |
| Heavy precipitation | Daily total > p95 of wet days (≥ 1 mm, ≥ 100 wet days needed) + IMD category label (64.5 / 115.6 / 204.5 mm) | IMD rainfall categories |
| Strong wind | Daily max > p99 *and* Beaufort label (near gale ≥ 13.9, gale ≥ 17.2 m/s) | WMO Beaufort |
| Abnormal pressure | Seasonal standardised anomaly \|z\| ≥ 2.5 | — |
| Fires (context) | Count/summary of FIRMS detections in the AOI and period | FIRMS |
| Trend | Annual means of ≥ 90 %-complete years; Theil–Sen slope + Mann–Kendall (Kendall τ) p-value | Sen (1968); Kendall (1975) |

**Abstention:** with fewer than 10 reference years, the detector returns an `insufficient_reference` record instead of an event. No detector outputs a probability or confidence percentage; each detection lists the method, thresholds, measured values, data-quality block (reference years, completeness) and caveats.

## 3. Method comparison (`validation.compare_methods`)

For a labelled period, four detectors are run on the same series and scored with precision, recall, F1 and false-alarm ratio: fixed threshold, seasonal percentile, robust z (median/MAD, |z| ≥ 2), Isolation Forest (contamination 0.05, fit on reference years only). Scores require ≥ 5 labelled days and are explicitly marked *indicative* when labels are approximate (as in Demo F).

## 4. Assumptions & limitations

- Grid cells (POWER 0.5° × 0.625°, ERA5 0.25°) smooth urban heat and terrain: absolute Tmax at Safdarjung can exceed the grid-cell value by several °C. Detection is about *anomaly relative to the cell's own climate*, which is less sensitive to this bias than absolute thresholds — but the IMD absolute criteria (40/45 °C) are affected and are therefore reported as a flag, not as an official IMD declaration.
- POWER recent days come from GEOS FP-IT and are replaced by MERRA-2 later; values may change by tenths of a degree.
- No station data source (IMD/GSOD) is integrated; validation against stations is planned (Phase 3).
