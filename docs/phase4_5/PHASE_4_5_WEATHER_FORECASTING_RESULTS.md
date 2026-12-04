# Phase 4.5 — Weather Forecasting Results (ATM-001)

**Run:** `experiments/runs/20261203T163217Z_atm001_postprocessing`. GitHub Actions, 3 Dec 2026; 10 min; peak 471 MB.
**Data:**
* Forecasts: GFS (`gfs_seamless`), archived by lead day, from the Open-Meteo Previous Runs API.
* Observations: NOAA ISD-Lite hourly reports.

**Periods:**
* Train: 2024.
* Validation: Jan–Mar 2025.
* Test: Apr–23 Aug 2025. The test period is reported once.

**Stations:**
* Retrieved: VIDP (Delhi), VOMM (Chennai), VAAH (Ahmedabad), and VIJP (Jaipur, held out as the *unseen* station).
* Lost to network timeouts: VABB, VECC, VOHS and VOBL (TLS handshake). The script now retries.

**Rule (pre-registered):** a post-processing method is *supported* at a lead only if, on **validation**, its MAE improvement over **both** raw GFS and 24-hour persistence has a 95 % day-block bootstrap interval entirely above zero.

## Test period: mean absolute error (same stations, later period)

| Variable | Lead | Raw GFS | Persistence (24 h) | Station climatology | Bias-corrected | Linear MOS | Gradient-boosting MOS |
|---|---|---|---|---|---|---|---|
| 2 m temperature (°C) | day 0 | 2.28 | **1.47** | 2.22 | 1.80 | 1.75 | 1.49 |
| | day 1 | 2.65 | **1.47** | 2.22 | 2.19 | 1.97 | 1.69 |
| | day 2 | 2.80 | **1.76** | 2.21 | 2.34 | 2.05 | 1.80 |
| | day 3 | 2.78 | 1.94 | 2.21 | 2.36 | 2.07 | **1.87** |
| 10 m wind (m/s) | day 0 | 1.57 | 1.29 | 1.07 | 1.34 | 1.12 | **1.04** |
| | day 1 | 1.82 | 1.29 | 1.07 | 1.49 | 1.16 | 1.07 |
| | day 2 | 1.91 | 1.37 | **1.07** | 1.53 | 1.19 | 1.10 |
| | day 3 | 1.98 | 1.38 | **1.07** | 1.56 | 1.19 | 1.10 |
| 2 m relative humidity (%) | day 0 | 16.7 | **7.5** | 11.9 | 8.4 | 8.4 | 7.6 |
| | day 1 | 18.3 | **7.5** | 11.9 | 9.9 | 8.8 | 8.6 |
| | day 2 | 19.0 | 9.0 | 11.9 | 10.4 | 9.2 | 9.3 |
| | day 3 | 18.6 | 10.0 | 11.9 | 10.3 | **9.4** | 9.6 |
| 6-h precipitation | all | — | — | — | — | — | — |

About 9,650–9,690 forecast–observation pairs per cell. Random-forest and ridge MOS are close to gradient boosting and linear MOS respectively (`metrics.json`).

## Findings

1. **Raw GFS is less accurate than "same as yesterday" at these stations** for temperature and humidity, at every lead. The relative-humidity error (17–19 %) is large. Before this finding is relied on, the next run checks timing alignment (`timing_alignment`, added to the script) to rule out an artefact. Station climatology also beats raw GFS for wind.
2. **Statistical correction (MOS) roughly halves the raw-GFS error** (all improvement intervals above zero). For temperature and humidity, however, it does **not** reliably beat persistence. The test intervals of improvement over persistence include or lie below zero at most leads. No temperature or humidity post-processing is supported.
3. **Wind MOS meets the rule** at every lead on validation, and the test confirms it beats raw GFS and persistence (gradient boosting: 0.18–0.31 m/s better than persistence). However, it is **no better than station climatology** at day 1 or later, and it is **much worse than raw GFS for strong winds** (above the training 95th percentile: MAE about 2.5–2.8 m/s vs 1.4–1.7 for raw). Its 10–90 % interval covered only 7–17 % of strong-wind observations. Since ATM-001 exists to flag *extreme* conditions, wind MOS is **not deployed**.
4. **Bias correction is not stationary.** At Chennai (VOMM), correcting the 2024 temperature bias made April–August 2025 worse (1.44 → 1.93 °C). The training year and the monsoon test period differ.
5. **Unseen station (Jaipur):** the same ordering holds. Gradient-boosting MOS gave 1.51 °C vs raw 1.69 °C and persistence 1.77 °C at day 0, but this is one station.
6. **Precipitation cannot be evaluated with ISD-Lite here.** These Indian airport stations report no 6-hour liquid-precipitation totals in ISD-Lite (1 report in 15 months), so the method abstained. A gauge or IMERG reference is needed.

## Consequence for the product

ATM-001 keeps issuing **raw model indicators**, labelled as forecasts. Its result limitations now state the measured point error. **No post-processed forecast is issued.** Scientific status: **Evaluated** (performance measured; not validated for skill).

Figures: `plots/atm001_{temperature,wind,rh}_mae_by_lead.png` and `…_mae_unseen_stations.png` in the run directory.
