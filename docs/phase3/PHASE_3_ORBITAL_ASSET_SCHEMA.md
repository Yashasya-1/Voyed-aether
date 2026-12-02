# Phase 3 — Orbital Asset Schema

| Brief item | Storage / source |
|---|---|
| Satellite name, operator, mission type, launch date, operational status | `infrastructure_assets.name`; `satellite_profiles.operator_name`, `mission_type`, `launch_date`, `operational_status` |
| NORAD ID, international designator | `satellite_profiles.norad_id` (unique per organisation), `international_designator` (from the OMM `OBJECT_ID` when catalogued) |
| Orbit classification | `satellite_profiles.orbit_class` (LEO / MEO / GEO / HEO), computed by AETHER-EXP-S01 `classify_orbit` |
| TLE / OMM records, epoch | `orbital_element_sets` (full OMM JSON, `epoch`, `source` = `celestrak` or `user_supplied`, `retrieved_at`); history kept, unique on (asset, epoch) |
| Inclination, eccentricity, period, perigee, apogee | `orbital_element_sets` columns, from SGP4 elements (WGS-72 constants as SGP4 requires) |
| Estimated orbital altitude | propagated per sample in orbital exposure (`timeline[].altitude_km`) |
| Mass, cross-section, Cd, ballistic coefficient, attitude, panel area, shielding, TID tolerance, frequencies, propulsion, constraints | `asset_parameters` with provenance (spacecraft schema). The Phase 1 `satellite_profiles.mass_kg / cross_section_m2 / drag_coefficient` columns are **deprecated** (no provenance) and not used by Phase 3 engines |

## Registration paths

1. **Public catalogue.** `GET /v1/infrastructure/spacecraft/lookup/{norad}` and registration with `spacecraft.norad_id` both retrieve the current GP element set from CelesTrak. If there is no data (a decayed, classified or unknown object), the call returns **404 not_in_catalogue** and nothing is invented.
2. **Manual.** `spacecraft.tle` takes two 69-character lines with valid checksums (mod-10 verified). They are converted to OMM with `sgp4.exporter.export_omm`, and the source is recorded as `user_supplied`.
3. **Refresh.** `POST /assets/{id}/elements/refresh` appends a new epoch to the element history.

## Engineering parameters

Public catalogues provide orbital elements only. The lookup response says so explicitly. Mass, area, Cd and similar values are **never inferred**. The spacecraft schema accepts values with provenance, and drag analysis abstains until mass, area and Cd are recorded (Demonstration D/E paths; API test `test_spacecraft_lookup_register_and_orbital_exposure`).
