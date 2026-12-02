# Phase 3 — Terrestrial Asset Schema

Every item in the brief's §5 maps either to a column on `infrastructure_assets` or to a key in the type's specification schema, stored in `asset_parameters`. The full key list is in `PHASE_3_INFRASTRUCTURE_CLASSIFICATION.md`.

| Brief item | Storage |
|---|---|
| Unique asset identifier | `id` (UUID) + optional `asset_code` (unique per organisation) |
| Asset name, organisation, category | `name`, `organisation_id`, `category` (FK `asset_categories`) |
| Operational status | `operational_status` (operational, under construction, planned, standby, decommissioned, unknown) — distinct from the record `status` (active / archived) |
| Construction date | `construction_date` |
| Geographic location / boundary | `geometry` (point/line/polygon/multipolygon/bbox), `location` (representative point), `geometry_kind` |
| Description, criticality, responsible personnel | `description`, `criticality` (1–5, organisation-defined), `responsible_person` |
| Latitude, longitude, elevation | derived from `geometry`; `elevation_m` (user value) and DEM elevation in exposure results (`terrain`) |
| Surrounding terrain, nearby water bodies, distance from coastline, land cover, drainage | parameters `surrounding_terrain`, `nearest_water_body`, `distance_to_water_body_km`, `distance_to_coast_km`, `land_cover`, `drainage_characteristics` (user or public source) |
| Physical dimensions, materials, structural configuration, foundation, design specification | `length_m`, `width_m`, `height_m`, `footprint_area_m2`, `construction_materials`, `structural_configuration`, `foundation_characteristics`, `design_standard` |
| Operating temperature limits, wind tolerance, flood tolerance, ingress protection, equipment | `operating_temperature_min_c` / `_max_c`, `design_wind_speed_ms` (state the averaging period), `flood_tolerance_m`, `ingress_protection`, `equipment_specifications` |
| Operating schedule, maximum permissible conditions, shutdown thresholds, maintenance, disruptions, incidents, emergency procedures | `operating_schedule`, `max_permissible_conditions`, `shutdown_thresholds` (narrative — numeric limits belong in `operational_thresholds`), `maintenance_requirements`, `historical_disruptions`, `historical_environmental_incidents`, `emergency_procedures` |

## Provenance and unknowns

Each `asset_parameters` row has:

- `provenance`: user-provided, manufacturer specification, public source, model estimate, engineering assumption, or **unknown**;
- `source_reference`;
- optional `uncertainty`;
- `recorded_by` and timestamps.

Database checks (RLS tests Q07 and Q08) and API validation enforce three rules:

1. An unknown parameter carries **no value**.
2. Any other provenance **must carry a value**.
3. Manufacturer, public-source, model and assumption values **must cite** a source, method or reasoning.

Units are fixed by the schema. A value in a different unit is rejected, never silently converted. Physical bounds are checked, for example a cut-out speed between 10 and 40 m/s.

## Never invented

- The registration wizard pre-fills no values. Threshold suggestions are names only; a vitest test asserts that suggestions contain no limit values.
- The registration report and the explanation layer list the parameters that are missing, and the analyses that cannot run without them.
