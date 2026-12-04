# Phase 4.5 — Weather Data Validation

## Data sources

| Role | Source | Independence | Status |
|---|---|---|---|
| Forecasts | Open-Meteo Previous-Runs API: archived GFS (`gfs_seamless`) by lead day | — | Reachable from GitHub runners (connectivity check) |
| Observations | NOAA ISD-Lite hourly station data | Independent of the model | Moved from NCEI (now answers 301) to the NODD bucket `noaa-isd-pds` on AWS; ISD has had **no update after 24 Aug 2025** |

## Checks implemented

* **Units.** Both sides are in SI units (°C, m/s, %, mm). Relative humidity comes from ISD temperature and dew point, using Magnus (Alduchov & Eskridge 1996).
* **Precipitation.** Only the 6-h liquid accumulations reported at 00/06/12/18 UTC are used. Missing reports stay missing and are never set to zero.
* **Availability at issue time.** Lead *d* uses the run issued *d* days before the valid time. Persistence uses the observation *d* days earlier.
* **Missing station-years.** A year is treated as absent when NODD returns 404 and NCEI only redirects. Other errors raise. This is covered by a unit test.
* **Splits.** Train 2024; validation Jan–Mar 2025; test Apr–23 Aug 2025; a 3-day embargo at each boundary. Test stations are excluded from training.

## Live runs so far

| Run | Outcome |
|---|---|
| `20261203T021417Z`, `…035137Z`, `…052113Z` | **Failed at download**: every station returned 301 from NCEI. The cause was found and fixed in fix5 (NODD mirror, periods capped). |
| `20261203T163217Z` (suite `phase45`) | **Completed with 4 of 8 stations.** VABB, VECC, VOHS and VOBL failed with TLS handshake timeouts (the script now retries 3 times). About 13,400–14,000 hourly observations and 56,292 forecast values per station; the grid elevation is within 2–12 m of each station. Results: `PHASE_4_5_WEATHER_FORECASTING_RESULTS.md`. |

## Finding from the live run

ISD-Lite contains essentially **no 6-hour precipitation** for these stations (VIDP: 1 report; the others: 0). Precipitation evaluation therefore abstains, which is correct behaviour, and needs another reference.

## Known limits

* The test period spans the monsoon onset, which is a seasonal shift relative to the validation period. This is disclosed.
* ISD-Lite hourly maxima underestimate the thermometer Tmax.
* Eight Indian stations only (VIDP, VABB, VOMM, VECC, VAAH, VOHS, VIJP, VOBL; test stations VIJP and VOBL).
