# Phase 3 — Scientific Validation

Two kinds of evidence are kept apart here:

- **Software correctness**: the code implements the stated method. This is shown by tests with analytic references or synthetic inputs.
- **Scientific validation**: the method's outputs agree with the real world. This requires real observations.

**Status:** the analytic and reference-case validation is complete for geospatial calculations, drag and SGP4. Real-data validation of exposure and monitoring is **pending**. Demonstrations A–D and F were BLOCKED in the build environment because all scientific hosts are denied there. They are ready to run in the GitHub Actions workflow `demonstrations.yml`, which has internet access.

## 1. Geospatial calculations

| Item | Reference | Result | Evidence type |
|---|---|---|---|
| Coordinate transformation (UTM 44N ↔ WGS-84) | exact synthetic raster cell lookup | exact | analytic / synthetic |
| Geodesic distance | Vincenty (1975) Flinders Peak–Buninyong 54,972.271 m | ≤ 1 cm | **published reference** |
| Equatorial degree | a·π/180 | ≤ 1 mm | analytic |
| Polygon area (0°, 23°, 60°) | ellipsoidal quadrangle formula | ≤ 0.01 % | analytic |
| Polygon intersection / overlap | constructed half overlaps | ≤ 0.2 % | synthetic |
| Raster sampling and zonal statistics | known-value raster | exact | synthetic |
| Buffer area | inscribed-polygon ratio | ≤ 0.2 % | analytic |
| Slope (Horn) | 30° plane | 1e-9° | analytic |

## 2. Environmental exposure

| Item | Evidence | Type |
|---|---|---|
| Units (canonical; threshold unit must match; no silent conversion) | THR unit-mismatch test, API validation test | software |
| Temporal alignment (common timestamps; observed vs forecast separation; lead time) | THR multi-condition and forecast tests | synthetic |
| Spatial alignment (nearest grid cell, de-duplication, worst case across extent) | EXP-E01 extended-asset test; API line test | synthetic |
| Forecast lead times | measured from retrieval; model run time not reported by Open-Meteo (stated) | software |
| Missing data | null handling, missing-variable reporting, stale data → insufficient information | synthetic |
| Provenance | every result carries sources, resolution, kinds and warnings; stored with records | software |
| Real data (Rajasthan solar farm, Jaipur airport, highway corridor) | Demos A–C | **pending — BLOCKED here** |

## 3. Orbital calculations

| Item | Evidence | Type |
|---|---|---|
| SGP4 reference comparison | Vallado et al. (2006) case 00005 < 1 mm (Phase 2) | **published reference** |
| Epoch handling | OMM epoch normalisation; element age reported; > 7 days flagged | software |
| Coordinate transformation | TEME → ITRS (Skyfield); Skyfield and direct sgp4 radii agree < 1 m (Phase 2 Demo E check) | consistency |
| Orbital position and ground track | LEO / MEO / GEO / HEO classes from synthetic elements; altitude band checks | synthetic |
| Live ISS propagation with GFZ indices | Demo D | **pending — BLOCKED here** |

## 4. Atmospheric drag

| Item | Evidence | Type |
|---|---|---|
| Dimensional consistency | symbolic SI bookkeeping | analytic |
| Analytical reference cases | force value (rel 1e-12); co-rotation; King-Hele da/dt | analytic |
| Numerical consistency | perturbation ratios match analytic elasticities | analytic |
| Sensitivity analysis | Demo E table: density, mass, Cd, area, velocity (±20 %) | **PASS (offline)** |
| Parameter uncertainty | first-order propagation; skewness caveat | analytic |
| Density model behaviour | NRLMSIS 2.0 rises with F10.7 and Ap, falls with altitude; quiet solar minimum at 400 km in 1e-13–1e-11 | model behaviour (not validated against accelerometer-derived densities) |

## 5. Threshold evaluation

| Case | Result |
|---|---|
| Upper and lower limits | tested |
| Boundary conditions (equal is not an exceedance; margin gives approaching) | tested |
| Duration (run length, gaps) | tested |
| Missing values | tested |
| Stale observations | tested |
| Multiple simultaneous thresholds | tested |

## 6. To complete validation

1. Push to GitHub.
2. Run **Actions → Scientific demonstrations (live data) → Run workflow**.
3. Download the `scientific-demonstrations` artifact, which contains the Phase 2 and Phase 3 reports and the connectivity JSON.
4. Attach the reports to this document and re-grade `PHASE_3_FINAL_VERDICT.md`.
