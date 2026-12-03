# AETHER-ATM-001 — Extreme Weather Intelligence

Code: `engines/aether_engines/earth_ai/atmosphere.py`; job `atmospheric_forecast`; experiment `scripts/experiments/atm001_postprocessing.py`.

## Policy

Voyed does not train or run a weather model. GraphCast, Pangu-Weather, FourCastNet and Aurora were reviewed (literature review §3): they need gridded initial conditions and GPU-class compute for practical use, and several have non-commercial weight licences. Phase 4 therefore (1) derives indicators from established NWP and (2) post-processes NWP point forecasts statistically, claiming skill only where validated.

## Indicators (job output)

From Open-Meteo hourly fields (GFS / ECMWF IFS / best match): CAPE, CIN, 10 m and 500 hPa wind (bulk shear ≈ 0–5.5 km), WMAXSHEAR = √(2 CAPE) × shear, MSL pressure tendency over 3 h and 24 h, hourly precipitation and complete-day totals with IMD categories (64.5 / 115.6 / 204.5 mm), and a convective-environment screen (CAPE ≥ 1000 J/kg, CIN > −50 J/kg, shear ≥ 10 m/s — configurable). Missing model fields are reported as missing, never estimated. Lead times are measured from retrieval because the endpoint does not report the model initialisation time; this is stated on every result.

When an asset is selected, its Phase 3 thresholds are evaluated on the forecast with THR-001, giving first exceedance (potential arrival time), duration and lead time; `forecast_records` and `infrastructure_exposure_predictions` are stored. Uncertainty: none (deterministic run), stated explicitly.

## Post-processing models (per lead bucket)

Raw NWP · persistence (observation N days before the valid time) · climatology (station × month × hour mean of training observations) · additive bias correction · linear MOS (OLS on forecast + diurnal/seasonal harmonics) · gradient-boosting MOS · gradient-boosting quantile regression (10 %/90 %) for an 80 % interval.

Protocol: Open-Meteo Previous Runs API (archived GFS: d0 = latest run, dN = run issued N days earlier) paired with NOAA ISD-Lite hourly station observations; time-ordered train (2024-01 → 2025-03), validation (2025-04 → 2025-09), test (2025-10 → end) with 3-day embargoes; two stations (VIJP, VOBL) excluded from training to test spatial generalisation. Skill at a lead bucket is **claimed only** if the validation day-block bootstrap 95 % interval of MAE improvement is above zero versus both raw NWP and persistence (`supported_leads`). Persistence-only errors at 1, 3, 6, 12, 24, 48 and 72 h are reported from observations.

Lead times 1/3/6/12 h cannot be evaluated for NWP here: the archive is organised by lead day. This is reported, not hidden.

## Status

* Indicators: software tested (synthetic and analytic cases).
* Post-processing: pipeline tested offline with synthetic pairs (bias correction and MOS beat a biased raw forecast; interval coverage 0.6–0.95). **Real-data experiment not yet executed**: blocked here (no network), and the first GitHub Actions run failed because NOAA retired direct ISD-Lite downloads from NCEI (HTTP 301 to the NOAA NODD bucket). The downloader now reads `noaa-isd-pds.s3.amazonaws.com/isd-lite/data/` with NCEI as fallback; note that ISD is superseded with no update after 2025-08-24, so the experiment's default periods are train 2024, validation Jan–Mar 2025 and test Apr–Aug 2025 (ending 23 Aug 2025). The test period includes the monsoon onset, a seasonal shift from validation. A third GitHub run failed only because the earlier defaults asked for 2026 files. Model `atm001-mos-t2m` is registered as **blocked** and is not applied in the web application.
