# Phase 4 — Infrastructure Exposure Integration

Code: `engines/aether_engines/earth_ai/hazard_exposure.py` (engine id AETHER-EXP-H01); database `infrastructure_exposure_predictions`, function `hazards_for_asset(asset, since)`; API `GET /v1/earth-ai/assets/{id}/hazards`.

| Hazard source | Exposure computed | Fields |
|---|---|---|
| Observed flood/surface water (FLD-001) | geometry overlap of the full asset geometry with hazard polygons | intersects / within radius / not exposed; overlap fraction (area for polygons, length for lines); distance (sampled along extended assets) |
| Static susceptibility (FLD-002) | overlap with "high" HAND class (radius 500 m) | as above, labelled static |
| Forecast conditions (ATM-001 / THR-001) | threshold exceedance on the forecast series | class, potential arrival (first exceedance), expected duration, lead time, uncertainty (none — deterministic) |
| Wildfire clusters (FIR-001) | proximity of clusters to the asset | count within radius, nearest clusters |
| Cyclone tracks (CYC-001) | closest approach, hours within radius, wind-radius check | km, time, intensity |
| Heat / drought | point events stored for the analysed location | — |

Extended assets (roads, railways, transmission lines, polygons) are evaluated across their whole geometry: overlap uses the complete geometry and distances use points sampled every 1 km along it.

Every record states: "Exposure indicates coincidence with a hazard; it does not establish damage or failure (Phase 6)." Results also list what cannot be determined (depth, velocity, duration beyond the observation, functional impact).

Demo C (real FLD-001 water from the Spain chip × demonstration geometries): a hypothetical 4.6 km road intersects water over 26 % of its length (1,190 m); a hypothetical facility lies 501 m from water (within the 5 km radius). Figure: `docs/phase4/figures/fld001_exposure_map.png`.

Database integrity: the exposure organisation must equal the asset's organisation (trigger), so an engine bug cannot attach one organisation's hazard to another's asset (RLS test R06).
