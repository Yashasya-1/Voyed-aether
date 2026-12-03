# AETHER-HTW-001 — Heatwave Intelligence

Code: `engines/aether_engines/earth_ai/heatwave.py`; job `heatwave`.

## Definitions (no universal threshold)

The user chooses the IMD region type; other regions return "not applicable".

| IMD criterion (single station) | Plains | Coastal | Hills |
|---|---|---|---|
| Minimum Tmax for consideration | 40 °C | 37 °C | 30 °C |
| Heat wave (departure from normal) | 4.5–6.4 °C | ≥ 4.5 °C | 4.5–6.4 °C |
| Severe heat wave (departure) | > 6.4 °C | > 6.4 °C | > 6.4 °C |
| Heat wave (absolute) | Tmax ≥ 45 °C | — | — |
| Severe heat wave (absolute) | Tmax ≥ 47 °C | — | — |

IMD **declares** a heat wave when criteria hold at ≥ 2 stations of a meteorological sub-division on ≥ 2 consecutive days; the engine evaluates one location and reports ≥ 2-day runs as a single-location indicator, not a declaration.

Percentile definition (Perkins & Alexander 2013): ≥ 3 consecutive days with Tmax above the calendar-day 90th percentile of a ≥ 20-year reference (15-day window).

Derived quantities: NWS heat index (Rothfusz regression with NWS adjustments; checked: 32.2 °C / 50 % → 94.6 °F, NWS table 95 °F) and wet-bulb temperature (Stull 2011; checked: 20 °C / 50 % → 13.7 °C, the paper's worked example), reported only inside the formula's validity range.

## Data and labels

Reference normals: NASA POWER (MERRA-2) 1991–2020 — **model reanalysis, not IMD station normals** (stated in every result). Recent days: NASA POWER. Forecast days: Open-Meteo, with lead days. Heat index and wet-bulb use daily-mean RH with Tmax, which overstates coincident humidity (stated).

## Infrastructure

Solar farms, power stations, substations, data centres, railways, industrial and agricultural facilities are flagged as heat-relevant asset types; exposure is reported as threshold exceedance via THR-001 on the asset's configured limits. No equipment failure probabilities are produced.

## Status

Software tested (IMD classification table, percentile events, forecast labelling, formula reference values). Not evaluated against IMD heat-wave bulletins (no machine-readable archive was reachable).
