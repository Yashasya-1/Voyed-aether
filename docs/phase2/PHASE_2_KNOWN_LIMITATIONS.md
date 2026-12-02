# Phase 2 — Known Limitations

## Validation

1. **No real data was fetched during the build.** Every scientific provider was blocked by the workspace network proxy. All live behaviour is unverified until the following run on a networked machine: `scripts/check_connectivity.py` and `scripts/run_demonstrations.py`. Phase 2 is not scientifically validated.
2. Adapter parsers were written against official documentation and response samples, and tested on fixtures. Most fixtures are **SIMULATED** (labelled in file names and `fixtures/README.md`). Only GFZ Kp (10–12 May 2024) and the Kyoto Dst excerpt are transcribed real records. A provider changing its format would surface as `validation_failed`, not as wrong numbers.
3. No station observations (IMD, GSOD) are integrated, so model, reanalysis and satellite values are not validated against ground truth.

## Data coverage

4. Not integrated: GPM IMERG, MODIS/VIIRS LST and reflectance (Earthdata Login); Sentinel-1; geostationary imagery (Himawari, INSAT-3D/3DR, Meteosat, GOES); ECMWF CDS native; MOSDAC; OMNI; SOHO. Reasons are in the catalogue §2.
5. The globe's weather layer is a ≤100-point **current-value** sample from model output. It is not a rendered raster field and has no time slider for weather. Time selection applies to orbital tracks and analyses.
6. FIRMS stays inactive until you add a `FIRMS_MAP_KEY`.
7. Open-Meteo is used for forecasts, ERA5 and geocoding, and its free tier is **non-commercial**. Commercial launch needs a plan change or a source replacement.

## Architecture

8. Analysis jobs run inside the API process. If the free host sleeps or restarts, running jobs are lost; on start-up they are marked failed with an explicit message, never left hanging. There is no durable queue, and a separate always-on worker needs a paid host.
9. Source status and the HTTP cache are per process and reset on restart. Durable history lives in `ingestion_runs`, but only when the service role key is configured.
10. There is no scheduled ingestion and no continuous monitoring. Data is fetched on demand, so the UI never claims continuous monitoring.
11. Sentinel-2 outputs sit in the API's local cache with a 24 h TTL and on ephemeral disk on Render. The `scientific-rasters` bucket and schema exist, but uploading to it is not wired (Phase 3).
12. The Phase 1 routes `/v1/space-weather/kp` and `/v1/orbital/*` still use the legacy `upstream.py` client rather than the adapter layer.
13. `apply_retention()` exists but is not scheduled automatically. Use `pg_cron` (see the deployment guide).
14. The in-memory rate limiter is per process and not shared across replicas.

## Science

15. Grid-cell values (POWER 0.5°×0.625°, ERA5 0.25°) differ from point and station values, especially for urban heat and terrain. IMD absolute criteria are therefore reported only as flags.
16. ENV-001 thresholds describe statistical rarity, not impact. SW-001 impacts are NOAA's general scale descriptions only. There are no asset-level or infrastructure safety judgments, and the Phase 1 risk placeholder remains labelled "not validated".
17. SWPC Kp is a real-time estimate, and definitive GFZ Kp can differ in value and timing.
18. SDO JPEGs are browse images and are not calibrated data.
19. SGP4 accuracy (km-level) is unsuitable for conjunction assessment, which is not offered.
20. Demo F labels are approximate (regional IMD statement), so its precision and recall are indicative only.

## Operations

21. The user's earlier Supabase sign-in issue ("Sign-in failed") was not confirmed fixed. The diagnostic `actions.ts` replacement was provided, and the server log line `[auth] sign-in failed …` identifies the cause.
22. Supabase default SMTP sends only to team members. Inviting real users needs custom SMTP.
23. Starlette `TestClient`/httpx deprecation warning in API tests.
