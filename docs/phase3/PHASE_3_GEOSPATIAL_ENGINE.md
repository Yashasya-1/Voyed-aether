# Phase 3 — Geospatial Intelligence Engine (AETHER-GEO-001 v0.1.0)

Code: `engines/aether_engines/geospatial/geo001.py` and `geo_io.py` (import readers). Tests: `engines/tests/test_phase3_engines.py` (GEO section). PostGIS provides storage, GiST spatial indexes, `ST_Intersects` bbox queries (`assets_in_bbox`) and `ST_PointOnSurface`.

## 1. Functions

| Requirement | Implementation | Method |
|---|---|---|
| Coordinate validation | `validate_lonlat`, `parse_geometry` | range checks, a hint for swapped lat/lon, validity via GEOS (`explain_validity`), vertex limit, antimeridian refusal; never repairs |
| CRS transformations | `transform_coords`, `transform_geometry`, `utm_epsg` | PROJ via pyproj, always lon/lat axis order |
| Spatial intersection, point-in-polygon | `overlap`, `point_in_polygon` | GEOS predicates on lon/lat (RFC 7946 edge semantics) |
| Geographic distance | `distance_m` | **geodesic** on WGS-84 (Karney 2013, pyproj.Geod) |
| Distance to a geometry, proximity | `distance_to_geometry_m`, `proximity` | local azimuthal-equidistant projection centred on the query point, where distances from the centre are true |
| Areas and lengths | `area_m2`, `length_m`, `measure` | geodesic polygon area and perimeter (`Geod.geometry_area_perimeter`) |
| Buffer | `buffer` | local AEQD around the centroid; extent ≤ 2,000 km |
| Asset boundary analysis, sampling extended assets | `sample_points`, `sampling_description` | lines: geodesically equidistant points incl. both ends; polygons: representative point + AEQD grid clipped to the polygon; ≤ 25 points |
| Raster sampling | `raster_sample` | nearest cell, reprojected to the raster CRS, nodata → None |
| Zonal statistics | `zonal_stats` | cell-centre-in-polygon (or all-touched); continuous stats or categorical class percentages; pixel budget |
| Raster-to-vector | `raster_to_vector` | threshold mask → polygons (`rasterio.features.shapes`) → EPSG:4326 |
| Terrain elevation and slope | `terrain_from_dem`, `slope_horn`, `geographic_cell_size_m`; API: Copernicus DEM GLO-90 at sampling points | Horn (1981) 3×3 slope; geodesic cell sizes for lon/lat DEMs; line gradient between sampling points |
| Spatial indexing | `SpatialIndex` (STR-tree) + PostGIS GiST | envelope prefilter, then exact geodesic distance |

## 2. Validation (reproducible; `[analytic]` = closed-form or published reference)

| Test | Reference | Tolerance |
|---|---|---|
| Geodesic distance, Flinders Peak → Buninyong | Vincenty (1975): 54,972.271 m | 1 cm |
| 1° of longitude on the equator | a·π/180 = 111,319.4908 m | 1 mm |
| Area of a 1°×1° cell at 0°, 23°, 60° | ellipsoidal authalic-latitude quadrangle formula | 0.01 % (densified edges) |
| 1 km buffer area | 64-gon inscribed ratio (n/2π)·sin(2π/n) | 0.2 % |
| Point-to-polygon distance | geodesic reference | 0.1 % |
| Overlap fractions (polygon and line) | constructed half-overlap | 0.2 % |
| Raster sampling and zonal statistics in UTM 44N from WGS-84 polygons | synthetic raster with value = row index | exact |
| Horn slope on a 30° plane | analytic | 1e-9 ° |
| Arc-second cell size at the equator | a·π/648000 | 1e-9 relative |

## 3. Bounded by design

- Sampling: ≤ 25 points per asset.
- Buffer distance: ≤ 500 km.
- Local projections: extent ≤ 2,000 km.
- Zonal statistics: ≤ 4 M pixels.
- DEM window: ≤ 2 M pixels.
- Bbox queries: ≤ 400 deg².

## 4. Conventions that affect results

- Planar predicates use lon/lat straight edges. Over short asset-scale edges the difference from geodesic edges is negligible. For very long edges, densify the input.
- Sampling points that fall in the same model grid cell are de-duplicated in exposure (see the EXP-E01 doc), so a 25-point line over a 0.25° grid may yield only a few independent values. The count of distinct cells is reported.

## 5. Data sources investigated

| Need | Source | Status | Licence notes |
|---|---|---|---|
| Elevation (DEM) | Copernicus DEM GLO-90 via Open-Meteo elevation API | **integrated** (sampling points) | Copernicus DEM licence; attribution in results |
| Elevation (30 m) | Copernicus DEM GLO-30 COGs (AWS Open Data) | readers ready (`terrain_from_dem`); not wired | Same; tile download adds a domain to the allow-list |
| Land cover | ESA WorldCover 10 m (COG, AWS) | not integrated (`zonal_stats(categorical=True)` is ready) | CC BY 4.0 |
| Surface water | JRC Global Surface Water (Pekel et al. 2016) | not integrated | Copernicus/JRC terms — to verify |
| Coastlines | Natural Earth (public domain); OSM coastlines (ODbL) | not integrated; `distance_to_coast_km` is a user parameter | ODbL share-alike obligations for derived databases |
| Rivers | HydroRIVERS / HydroSHEDS | not integrated | Licence to verify before use |
| Public infrastructure | OpenStreetMap (Overpass API) | not integrated | ODbL; usage policy of public Overpass instances |

Results never contain a fabricated distance-to-water or land-cover class. Where a source is not integrated, the result states that it is not integrated.
