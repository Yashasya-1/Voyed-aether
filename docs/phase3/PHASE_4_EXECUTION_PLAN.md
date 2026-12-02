# Phase 4 — Execution Plan (Earth hazard intelligence)

The roadmap places Phase 4 as **Earth hazards**: floods, heat, wildfire and storms. Phase 3 now gives hazards a target: registered assets with geometry, limits and monitoring. Phase 4 therefore produces hazard footprints and feeds them into the existing EXP-E01 overlap and THR-001 machinery.

## Stage 0 — Close Phases 2 and 3 validation (blocking)

| # | Task | Exit criterion |
|---|---|---|
| 0.1 | Run `demonstrations.yml` on GitHub | Phase 2 A–F and Phase 3 A–H reports PASS, or defects are filed |
| 0.2 | Apply `supabase_upgrade_to_phase3.sql`; run the deployment post-checks | All five checks pass on the live project |
| 0.3 | Update both scientific validation documents and the verdicts | Grades backed by real-data reports |

## Stage 1 — Phase 3 debt

1. Integrate land cover (ESA WorldCover, CC BY 4.0) and surface water (JRC GSW, after a licence check) through COG zonal statistics. These fill `land_cover` and `distance_to_water_body_km` as `model_estimate` values with a method note; user values are never overwritten.
2. GLO-30 DEM tiles for a full slope raster over the asset (`terrain_from_dem`).
3. A grid-cell exposure cache shared across assets, to cut Open-Meteo calls.
4. A pan-aware overview map extent; an asset-page header for orbital assets.
5. A scheduled-monitoring template (GitHub Actions) plus a monitoring health panel.

## Stage 2 — Hazard footprints (new engines)

| Engine | Inputs | Output | Validation |
|---|---|---|---|
| AETHER-FLD-001 flood extent | Sentinel-1 GRD (backscatter change detection, Otsu thresholding) + JRC permanent water mask | flood polygons with acquisition time, uncertainty and false-positive caveats | compare with Copernicus EMS rapid-mapping products for selected Indian events |
| AETHER-FIRE-002 fire clusters | FIRMS VIIRS points → DBSCAN clusters → convex or alpha hull | active-fire footprints with FRP | spatial agreement with burned-area products (MCD64A1) |
| AETHER-HEAT-002 heat events | ENV-001 extended to forecast grids (Open-Meteo or GFS) | regional heat polygons by IMD criteria | IMD heatwave bulletins |
| AETHER-STORM-001 wind/rain events | forecast grids | exceedance polygons for configured limits | event comparison |

All hazard footprints are written to `environmental_events` with geometry. EXP-E01 already computes asset overlap fractions and distances to hazard geometries; Stage 2 connects the two.

## Stage 3 — Hazard-to-asset monitoring

- Monitoring evaluates both point thresholds and hazard-footprint intersections (for example "asset intersects the active flood extent").
- Alerts keep the same deduplication and cooldown model.
- Still **no** failure probabilities; risk remains Phase 6.

## Constraints carried forward

- Zero budget and CPU only.
- Sentinel-1 processing is bounded: AOI ≤ 0.25 deg², one scene pair per job.
- Every footprint is labelled observed (satellite-derived) or forecast.
- No safety certification.
- Continuous monitoring is not claimed without a verified scheduler.

## Definition of done

- Stage 0 reports attached.
- Each new engine has analytic or synthetic tests plus at least one real historical event compared with an official product.
- Hazard-overlap alerts verified end to end in the web app.
- Docs follow the Phase 3 pattern.
