# Phase 4.5 — Known Limitations

## Scientific

1. **Production flood maps use the weakest evaluated method.** Split-based Otsu scored IoU 0.30 on chips and over-maps water by about 2.6×. This is disclosed on every flood result and in the capability matrix. No compatible better model exists yet.
2. **No evaluation in the operational domain.** All flood evidence is on GEE GRD chips. Planetary Computer RTC whole-scene performance is unmeasured.
3. **Weather forecasts are raw GFS, and at the evaluated Indian stations they are less accurate than persistence** for temperature (MAE 2.3–2.8 °C) and humidity (17–19 %). Post-processing did not fix this enough to deploy. Precipitation could not be evaluated. The wildfire consistency check has not yet run.
4. **The heatwave and wildfire references are only partly independent** (IMD/ISD share stations; MCD64A1 uses active fires). Their results will be consistency checks.
5. **ISD-Lite ends on 24 Aug 2025.** Weather evaluation beyond that date needs a different observation source, for example NOAA's Global Historical Climatology Network hourly (GHCNh), the successor to ISD.
6. Sen1Floods11 labels include permanent water. The test score is dominated by one event (India, 68 of 83 chips).

## Operational

7. The job worker runs inside the API process, so jobs run only while the Render instance is awake. **No continuous monitoring.**
8. Render's free instance takes about one minute to wake after 15 idle minutes. The UI handles this; nothing keeps the instance awake.
9. Production configuration (CORS, site URLs, Supabase redirects) and the database upgrade are owner actions, and are not yet verified.
10. The hosting plans in use (Vercel Hobby, Open-Meteo free) are non-commercial.
11. No email, SMS or webhook alert delivery exists.

## Product

12. Hazard engines run interactively in their own workspaces. Only three analysis types run through the background queue and the standard results page (environmental anomalies, historical space weather, Sentinel-2 indices).
13. Reports are printed from the browser ("Save as PDF"). There is no server-side PDF generation and no reports for hazard-engine runs beyond their existing exports.
