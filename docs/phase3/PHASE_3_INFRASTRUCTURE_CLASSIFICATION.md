# Phase 3 — Infrastructure Classification

Source of truth: `engines/aether_engines/infrastructure/classification.py`. The database catalogue (`asset_categories`) is generated from it by `scripts/generate_infrastructure_seed.py`; a test (`test_database_seed_matches_classification`) fails if they drift.

## Design

- **Five groups, 39 types**, exactly as listed in the Phase 3 brief (A civil 12, B energy 8, C digital 5, D agricultural 5, E space 9).
- Each type declares allowed **geometry kinds**, relevant **environmental exposure variables**, and a **specification schema**. The schema is the shared terrestrial or spacecraft schema plus type-specific parameters.
- Schemas only **declare what may be recorded**. They contain no default or typical values. A parameter has a value only when someone records it with provenance.
- **Vulnerability models are not shared across types.** Phase 3 stores type-specific vulnerability records but evaluates none without a validated curve (see `PHASE_3_VULNERABILITY_FRAMEWORK.md`).
- **Functional subset.** Thirteen types have type-specific schemas exercised by tests and demonstrations:
  - terrestrial: solar farm, wind farm, airport, bridge, highway, railway, substation, transmission line, data centre;
  - orbital: LEO, MEO, GEO and HEO satellites, space station.
  The other types work end to end (registration, exposure, thresholds, monitoring) with the shared schema, and the UI labels them **generic schema**.
- **Phase 1 codes** (`building`, `industrial_facility`, `power_station`, `transmission_network`, `telecommunications`, `satellite`) are kept as `deprecated` with `maps_to` set, so existing assets remain valid. New registrations with a deprecated code are refused with a pointer to the replacement code.

## Catalogue

| Group | Code | Type | Geometry | Exposure variables | Schema |
|---|---|---|---|---|---|
| A Civil | `residential_building` | Residential building | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `commercial_building` | Commercial building | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `industrial_building` | Industrial building | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `bridge` | Bridge | point, line, polygon | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface | type-specific (4) ✔ functional |
| A Civil | `highway` | Highway | point, line | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface | type-specific (3) ✔ functional |
| A Civil | `tunnel` | Tunnel | point, line | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `railway` | Railway | point, line | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface | type-specific (4) ✔ functional |
| A Civil | `railway_station` | Railway station | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `airport` | Airport | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, wind_direction_10m, visibility | type-specific (4) ✔ functional |
| A Civil | `port` | Port | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| A Civil | `dam` | Dam | point, line, polygon | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface | type-specific (3) |
| A Civil | `reservoir` | Reservoir | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| B Energy | `solar_farm` | Solar farm | point, polygon, multipolygon, bbox | air_temperature_2m, surface_temperature, shortwave_radiation, wind_speed_10m, wind_gusts_10m, precipitation, cloud_cover, relative_humidity_2m, fire_proximity | type-specific (8) ✔ functional |
| B Energy | `wind_farm` | Wind farm | point, polygon, multipolygon, bbox | wind_speed_10m, wind_gusts_10m, air_temperature_2m, precipitation, fire_proximity | type-specific (7) ✔ functional |
| B Energy | `thermal_power_station` | Thermal power station | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| B Energy | `hydroelectric_station` | Hydroelectric power station | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| B Energy | `electrical_substation` | Electrical substation | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, kp_index | type-specific (2) ✔ functional |
| B Energy | `transmission_line` | Transmission line | point, line | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, kp_index | type-specific (4) ✔ functional |
| B Energy | `battery_storage` | Battery storage facility | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| B Energy | `oil_gas_facility` | Oil and gas facility | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| C Digital | `data_centre` | Data centre | point, polygon, multipolygon, bbox | air_temperature_2m, relative_humidity_2m, precipitation, wind_gusts_10m, fire_proximity | type-specific (4) ✔ functional |
| C Digital | `telecom_tower` | Telecommunications tower | point | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| C Digital | `ground_station` | Ground communication station | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, kp_index, xray_flux_long | generic |
| C Digital | `fibre_route` | Fibre-optic infrastructure | point, line | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| C Digital | `satcom_terminal` | Satellite communication terminal | point | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, xray_flux_long | generic |
| D Agricultural | `agricultural_land` | Agricultural land | polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface, shortwave_radiation | generic |
| D Agricultural | `irrigation_system` | Irrigation system | point, line, polygon | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, soil_moisture_surface | generic |
| D Agricultural | `greenhouse` | Greenhouse | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, shortwave_radiation | generic |
| D Agricultural | `water_storage` | Water storage facility | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| D Agricultural | `agri_processing` | Agricultural processing facility | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity | generic |
| E Space | `leo_satellite` | Low Earth orbit satellite | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm, thermospheric_density | generic ✔ functional |
| E Space | `meo_satellite` | Medium Earth orbit satellite | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm | generic ✔ functional |
| E Space | `geo_satellite` | Geostationary satellite | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm | generic ✔ functional |
| E Space | `heo_satellite` | Highly elliptical orbit satellite | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm, thermospheric_density | generic ✔ functional |
| E Space | `satellite_constellation` | Satellite constellation | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm | generic |
| E Space | `space_station` | Space station | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm, thermospheric_density | generic ✔ functional |
| E Space | `space_telescope` | Space telescope | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm | generic |
| E Space | `scientific_spacecraft` | Scientific spacecraft | orbit | kp_index, dst_index, proton_flux_ge10mev, xray_flux_long, solar_wind_speed, imf_bz_gsm | generic |
| E Space | `launch_facility` | Launch facility | point, polygon, multipolygon, bbox | air_temperature_2m, precipitation, wind_speed_10m, wind_gusts_10m, relative_humidity_2m, pressure_msl, fire_proximity, visibility, wind_direction_10m | generic |

## Shared terrestrial schema

| Key | Label | Section | Unit | Bounds |
|---|---|---|---|---|
| `surrounding_terrain` | Surrounding terrain | geographic | — |  |
| `nearest_water_body` | Nearest water body | geographic | — |  |
| `distance_to_water_body_km` | Distance to nearest water body | geographic | km | 0 |
| `distance_to_coast_km` | Distance from coastline | geographic | km | 0 |
| `land_cover` | Land cover | geographic | — |  |
| `drainage_characteristics` | Drainage characteristics | geographic | — |  |
| `length_m` | Length | engineering | m | 0 |
| `width_m` | Width | engineering | m | 0 |
| `height_m` | Height | engineering | m | 0 |
| `footprint_area_m2` | Footprint area | engineering | m² | 0 |
| `construction_materials` | Construction materials | engineering | — |  |
| `structural_configuration` | Structural configuration | engineering | — |  |
| `foundation_characteristics` | Foundation characteristics | engineering | — |  |
| `design_standard` | Design specification / standard | engineering | — |  |
| `operating_temperature_min_c` | Minimum operating temperature | engineering | °C | -90–60 |
| `operating_temperature_max_c` | Maximum operating temperature | engineering | °C | -40–150 |
| `design_wind_speed_ms` | Wind tolerance (design wind speed) | engineering | m/s | 0–120 |
| `flood_tolerance_m` | Flood tolerance (water depth) | engineering | m | 0 |
| `ingress_protection` | Water ingress protection (IP code) | engineering | — |  |
| `equipment_specifications` | Equipment specifications | engineering | — |  |
| `operating_schedule` | Operating schedule | operational | — |  |
| `max_permissible_conditions` | Maximum permissible environmental conditions | operational | — |  |
| `shutdown_thresholds` | Shutdown thresholds (narrative) | operational | — |  |
| `maintenance_requirements` | Maintenance requirements | operational | — |  |
| `historical_disruptions` | Historical disruptions | operational | — |  |
| `historical_environmental_incidents` | Historical environmental incidents | operational | — |  |
| `emergency_procedures` | Emergency response procedures | operational | — |  |

## Spacecraft schema

| Key | Label | Unit | Bounds | Note |
|---|---|---|---|---|
| `mass_kg` | Spacecraft mass | kg | 0.01 |  |
| `cross_section_m2` | Cross-sectional area (drag) | m² | 0.0001 | Area normal to the relative wind; depends on attitude. |
| `drag_coefficient` | Drag coefficient Cd | — | 0.5–5.0 | Dimensionless. 2.2 is a common free-molecular assumption — record it as an engineering assumption if used. |
| `ballistic_coefficient_kg_m2` | Ballistic coefficient m/(Cd·A) | kg/m² | 0.01 |  |
| `attitude_configuration` | Attitude configuration | — |  |  |
| `solar_panel_area_m2` | Solar panel area | m² | 0 |  |
| `radiation_shielding_mm_al` | Radiation shielding (Al-equivalent) | mm | 0 |  |
| `component_tid_tolerance_krad` | Electronic component TID tolerance | krad(Si) | 0 |  |
| `communication_frequencies` | Communication frequencies | — |  |  |
| `propulsion` | Propulsion capability | — |  |  |
| `operational_constraints` | Operational constraints | — |  |  |

## Type-specific parameters

- **Bridge**: `main_span_m` (m); `deck_material` (text); `vertical_clearance_m` (m); `crossing_water_body` (text)
- **Highway**: `length_km` (km); `lanes` (integer); `surface_type` (text)
- **Railway**: `length_km` (km); `track_gauge_mm` (mm); `electrification` (text); `rail_temperature_limit_c` (°C)
- **Airport**: `icao_code` (text); `iata_code` (text); `runways` (json); `aerodrome_elevation_m` (m)
- **Dam**: `dam_height_m` (m); `reservoir_capacity_mcm` (million m³); `spillway_capacity_m3s` (m³/s)
- **Solar farm**: `capacity_mw_dc` (MW); `capacity_mw_ac` (MW); `module_type` (text); `module_temp_coefficient_pct_per_c` (%/°C); `mounting` (enum); `tilt_deg` (°); `azimuth_deg` (°); `tracker_stow_wind_ms` (m/s)
- **Wind farm**: `turbine_count` (integer); `hub_height_m` (m); `rotor_diameter_m` (m); `cut_in_speed_ms` (m/s); `rated_speed_ms` (m/s); `cut_out_speed_ms` (m/s); `iec_wind_class` (text)
- **Electrical substation**: `voltage_kv` (kV); `transformer_count` (integer)
- **Transmission line**: `voltage_kv` (kV); `length_km` (km); `conductor_type` (text); `conductor_max_temp_c` (°C)
- **Data centre**: `it_load_mw` (MW); `cooling_type` (text); `cooling_design_ambient_c` (°C); `tier` (text)

## Provenance vocabulary

| Value | Meaning | Rule enforced (API and database) |
|---|---|---|
| `user_provided` | Entered by an organisation user without a cited document | value required |
| `manufacturer_specification` | From a manufacturer datasheet or specification (cite it) | value + source reference required |
| `public_source` | From a published public source (cite it) | value + source reference required |
| `model_estimate` | Estimated by a model or derived calculation (name the method) | value + method required |
| `engineering_assumption` | Explicit engineering assumption (state the reasoning); not a measured value | value + reasoning required |
| `unknown` | Value not known — recorded so the gap is visible | value must be empty |
