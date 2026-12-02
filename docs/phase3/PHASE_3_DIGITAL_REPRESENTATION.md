# Phase 3 — Infrastructure Digital Representation

A **lightweight digital representation** combines everything the platform knows about an asset. It is the foundation for later digital-twin work. It is **not** a validated engineering digital twin: there is no structural simulation, no real-time sensor synchronisation and no state estimation. The asset page and the API response (`limitations`) say this explicitly.

| Component | Terrestrial | Orbital |
|---|---|---|
| Location | geometry (point/line/polygon/bbox) + representative point + DEM elevation at sampling points | element-set history; SGP4-propagated positions and trajectory over a chosen window |
| Physical characteristics | `asset_parameters` (engineering section) with provenance | spacecraft parameters with provenance |
| Environmental exposure | `exposure_records` (current, forecast and historical) from AETHER-EXP-E01 | `exposure_records` (orbital) from AETHER-EXP-S01: thermospheric density, general space-weather context |
| Operational limits | `operational_thresholds` (cited sources) | operator-defined thresholds (monitoring of orbital assets is planned for Phase 5) |
| Historical observations | exposure history, monitoring executions, exceedance events, NASA POWER climatology | timelines stored with assessments |
| Monitoring configuration | `monitoring_configurations` | — |
| Sensor information | `equipment_specifications` parameter (text); no live sensor ingestion | `communication_frequencies` and similar parameters |
| Current environmental state | latest model analysis / forecast in the latest exposure record | latest orbital assessment |

## Visualisation

- **Terrestrial:** an asset-boundary map (Cesium) on the asset page, plus the clustered organisation map on `/infrastructure`.
- **Orbital:** the propagated 3D trajectory (`AssetMap` track) and an altitude-versus-time chart from the latest orbital assessment.

API: `GET /v1/infrastructure/assets/{id}` returns the whole representation: asset, parameters, thresholds, spacecraft, element sets, monitoring, vulnerability records, groups, recent exposure, type schema and limitations.
