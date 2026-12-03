# AETHER-CYC-001 — Cyclone Intelligence

Code: `engines/aether_engines/earth_ai/cyclone.py`; job `cyclone`; page `/earth/cyclone-intelligence`.

## Scope

* IBTrACS v04r01 CSV (subsets NI, ACTIVE, last3years) parsed into storms (SID, name, season, basin, fixes with WMO wind/pressure, agency, nature, distance to land, USA quadrant wind radii).
* Hourly interpolation between fixes (linear in time; longitude unwrapped at ±180°; interpolated points flagged).
* Historical playback: tracks are returned as ordered points and drawn on the globe; stored as `historical` hazard events with the best-track line.
* Asset proximity: closest approach (km), time of closest approach, intensity and IMD category at that time, hours within a radius (default 300 km), and an inside-34/50/64-kt-radius test where USA agency quadrant radii exist.
* IMD intensity categories by 3-minute sustained wind: depression 17–27 kt, deep depression 28–33, cyclonic storm 34–47, severe 48–63, very severe 64–89, extremely severe 90–119, super cyclonic ≥ 120.

## Official forecasts

`official_forecast()` wraps an agency track exactly as issued, requires the agency and product names, computes lead times and shows uncertainty only if the agency supplied it. No machine-readable RSMC New Delhi forecast feed was verified, so none is ingested automatically; the job states this. **Voyed generates no track or intensity forecasts and does not replace IMD/RSMC warnings.**

## Not done

ML intensity/track post-processing (no reachable archive of official NIO forecasts to train or verify against), forecast wind fields at assets, coastal surge.
