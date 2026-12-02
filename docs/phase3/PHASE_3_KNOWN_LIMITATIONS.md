# Phase 3 — Known Limitations

## Validation

1. **No live scientific data in the build environment.**
   - Phase 3 Demonstrations A–D and F are BLOCKED.
   - H is PARTIAL (the live exposure step is blocked).
   - Phase 2 Demonstrations A–F are still BLOCKED.
   - Phase 2 and the Phase 3 exposure paths are **not scientifically validated** until the live-data workflow runs.
2. **Security tests use a shim, not hosted Supabase.** They exercise the real database policies through a PostgREST-compatible shim, not the hosted Supabase PostgREST and GoTrue. Post-deploy checks are listed in the deployment guide.
3. **Density model not validated against observations.** NRLMSIS outputs were checked for physical behaviour, not against accelerometer-derived densities (e.g. GRACE-FO, Swarm).

## Data coverage

4. **Geospatial sources not integrated:** surface water (JRC GSW), land cover (ESA WorldCover), coastlines, river networks and OSM infrastructure. The readers and zonal statistics are ready, but the data paths are not wired. Distances to water or coast are user parameters only.
5. **Terrain is coarse.** Elevation comes from GLO-90 at the sampling points only, and line gradients are coarse. There is no full-resolution slope raster over the asset (`terrain_from_dem` exists, but GLO-30 tile retrieval is not wired).
6. **No direct observations for terrestrial exposure.** There are no station observations (IMD, GSOD, METAR). Terrestrial exposure uses model analyses and forecasts, and model visibility is not METAR/RVR.
7. **No flood observations.** Sentinel-1 flood mapping is Phase 4.
8. **Orbital radiation and plasma environment.** There is no radiation-belt model (AE9/AP9), no IGRF magnetic coordinates and no IRI ionosphere. Space-weather association uses global indices and is labelled general context.
9. **Unverified runway heading.** The VIJP runway true heading comes from secondary public sources, not the AIP.

## Architecture and operations

10. **No background scheduler.** Monitoring is on demand. Scheduled runs need an external caller, and 24/7 monitoring has not been operationally verified.
11. **No spacecraft monitoring.** Threshold monitoring of spacecraft is not active (Phase 5).
12. **Exposure is recomputed on request.** There is no gridded cache. Many assets in the same grid cell each trigger their own (cached) upstream request.
13. **Open-Meteo is non-commercial.** The free tier is non-commercial and limited to 10,000 calls/day, shared by all users of a deployment.
14. **Retention is not automatic.** `apply_retention()` must be scheduled (pg_cron). Hourly monitoring of many assets can outgrow Supabase Free without shorter retention.
15. **Import is per row.** Bulk import registers row by row (atomic per asset, not per file). A failed row does not roll back earlier rows; this is by design, and the report lists everything.
16. **Engineering parameters are not imported from files.** They must be added per asset.
17. **Legacy orbital columns.** The Phase 1 `satellite_profiles` mass, area and C_d columns are deprecated but still exist.
18. **Map extent.** The overview map loads a fixed 60–100°E, 0–40°N extent (India-focused, bounded query). Other regions are reachable through the lists. Panning the map does not reload the extent.
19. **UI details.** The detail page header shows "Terrestrial Infrastructure" for spacecraft too, and the sidebar highlight on asset pages is approximate.

## Science boundaries (by design, not defects)

20. No fragility curves, failure probabilities, risk scores or safety rankings. Exposure-only unless a validated curve is recorded (Phase 6).
21. No structural integrity assessment, safety certification, landing or take-off clearance, conjunction assessment or re-entry prediction.
22. Drag results are preliminary: constant density, circular orbit and constant attitude. They are not decay predictions (Phase 5).
