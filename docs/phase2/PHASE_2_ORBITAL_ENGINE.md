# Phase 2 — Orbital Engine

Code: `engines/aether_engines/orbital_mechanics/propagation.py`, `engines/aether_ingest/adapters/space_assets.py` (CelesTrak). Tests: `test_orbital.py`.

## 1. Capabilities

| Capability | Status |
|---|---|
| Catalogue search by NORAD ID or name (regex-validated), and by CelesTrak group | Implemented; results bounded (≤ 25 objects per name search) |
| OMM JSON parsing → SGP4 (`sgp4` library, WGS-72 constants as required by SGP4) | Implemented; epoch normalised to fractional-second ISO format |
| Propagation TEME → ITRS → WGS-84 geodetic (Skyfield) | Implemented |
| Orbital parameters: period, semi-major axis, perigee/apogee altitude, inclination, eccentricity, element age | Implemented (`orbital_parameters`) |
| Ground tracks / positions on the globe; add satellite by NORAD ID | Implemented in web globe |
| Persisted catalogue table `satellite_catalogue` | Schema + RLS done; populated by ingestion runs when the service key is configured |

## 2. Verification

- **Vallado, Crawford, Hujsak & Kelso (2006), "Revisiting Spacetrack Report #3", test case 00005**: TEME position at t = 0 reproduced to < 1 mm (unit test).
- Demo E (pending network): for ISS, Hubble, CARTOSAT-3, INSAT-3DR — Skyfield vs direct sgp4 radius agreement < 1 m, altitude inside perigee–apogee band, |latitude| ≤ inclination, element age < 7 days.

## 3. Limitations (stated in UI)

- SGP4 + GP elements: typical errors ~1 km at epoch growing ~1–3 km/day for LEO; not suitable for conjunction assessment or collision-avoidance decisions. Voyed does **not** provide conjunction screening.
- Element sets come from the US Space Force catalogue via CelesTrak; classified objects are absent.
- `FRAME_NOTE` is returned with every propagation describing TEME → ITRS conversion (polar motion neglected; sub-metre at LEO, far below SGP4 error).
