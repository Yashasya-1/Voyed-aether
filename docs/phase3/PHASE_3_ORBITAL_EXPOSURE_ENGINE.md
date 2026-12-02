# Phase 3 — Orbital Exposure Engine (AETHER-EXP-S01 v0.1.0)

Code: `engines/aether_engines/exposure/orbital.py`; API: `POST /v1/infrastructure/assets/{id}/exposure` with `mode: orbital`. The window is at most 7 days and at most 2,000 samples, with a step of at least 60 s.

## 1. Implemented

| Capability | Method |
|---|---|
| Orbit classification | LEO when apogee < 2,000 km. GEO-synchronous when \|P − 1436.07 min\| ≤ 30 and e < 0.05 (geostationary if i < 1°). HEO when e ≥ 0.25. MEO otherwise. Near-polar LEO is flagged as possibly sun-synchronous (unverified). |
| Time-dependent position | SGP4 propagation (Skyfield/sgp4) of the latest stored element set, TEME → ITRS → WGS-84. Labelled an **estimate from mean elements, not tracking**, with the element age and a typical error statement. |
| Thermospheric density along track | **NRLMSIS 2.0** (Emmert et al. 2021) via `pymsis` (MIT wrapper, model code bundled, runs offline), only when perigee < 1,000 km. |
| Drivers | Observed: GFZ F10.7 (previous day) and the 81-day centred mean, plus daily Ap. Or explicit user scenario values, labelled assumptions. Missing drivers → density is not computed and the result says why. |
| Space-weather correlation | Nearest-in-time Kp (GFZ), Dst, ≥10 MeV protons and X-ray flux attached to each sample. Summary of max Kp → G, max protons → S, max X-ray → R. Labelled **general space-weather context**. |
| Altitude-dependent context | Per orbit class, a list of physically relevant processes (drag, SEP access at high latitude, SAA, outer-belt electrons at MEO, GEO charging context), stated as context, not measurements. |
| Preliminary drag sensitivity | AETHER-DRAG-001, only with mass, area and Cd recorded with provenance; otherwise `insufficient_information` with the missing keys. |

## 2. Models investigated

| Model | Availability / licence | Inputs | Decision |
|---|---|---|---|
| NRLMSIS 2.0 | `pymsis` (MIT), NRL model source distributed with the package | F10.7, F10.7a, Ap (7-element), time and position | **Implemented** (CPU, ~1 ms per point) |
| NRLMSISE-00 | same package (`version=0`) | same | available; not the default |
| JB2008 | Space Environment Technologies; needs proprietary or commercial solar indices (S10, M10, Y10, DTC) | indices not freely available as a live feed | **Not implemented** |
| DTM-2020 | CNES/ESA codes; licence and distribution vary by version | F30 and other indices | Not implemented (Phase 5 candidate) |
| IGRF-14 | public coefficients (IAGA); Python packages exist | date and position | Not implemented in Phase 3; needed for magnetic latitude and cutoff rigidity (Phase 5) |
| IRI-2020 | public Fortran code | many drivers; heavy | Not implemented (Phase 5 candidate) |
| AE9/AP9 radiation belts | US Air Force; distribution conditions apply | — | Not implemented. Radiation-belt conditions are context only |

## 3. Not done (stated in every result)

- No conjunction screening.
- No re-entry prediction.
- No operational clearance.
- No local radiation, plasma or charging environment. Global indices are not treated as local conditions (spec §10).

## 4. Validation

| Check | Evidence |
|---|---|
| Orbit classes LEO / MEO / GEO / HEO | `test_orbit_classification` (synthetic element sets) |
| Abstention without spacecraft parameters; GEO drag not applicable | `test_orbital_exposure_abstains_without_spacecraft_parameters` |
| Index correlation, G/S mapping | `test_space_weather_correlation` |
| NRLMSIS physical behaviour (density increases with F10.7 and Ap, decreases with altitude; range) | `test_msis_physical_behaviour` |
| SGP4 reference (Vallado 2006) | Phase 2 test, < 1 mm |
| ISS with live CelesTrak and GFZ data | Phase 3 Demonstration D — **blocked in the build environment** |
