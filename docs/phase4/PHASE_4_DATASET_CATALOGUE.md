# Phase 4 — Dataset Catalogue

Accessibility was tested from the build workspace on 2026-12-02 (outbound access limited to package registries and `raw.githubusercontent.com`). "Integrated" means an adapter exists and is used by an engine.

| Dataset | Provider / access | Integrated | Used by | Reachable here | Notes |
|---|---|---|---|---|---|
| Sen1Floods11 sample chip | GitHub (authors' repo) | yes (`research_datasets.fetch_sample`, SHA-256 pinned) | FLD-001 experiments, demos A/C/E/F/G/H | **yes** | 1 chip, Spain, 17 Sept 2019 |
| Sen1Floods11 v1.1 hand-labelled (446 chips) | Public GCS bucket via JSON API (MD5 verified) | yes (`list_layer`, `download`) | FLD-001 full experiment | no (403) | runs in GitHub Actions |
| Sentinel-1 RTC | Microsoft Planetary Computer STAC + SAS token | yes (`PlanetaryComputerAdapter`) | `flood_detection`, `data_fusion` jobs | no | gamma0, 10 m |
| JRC Global Surface Water | Planetary Computer | yes | permanent-water reference | no | occurrence % |
| Copernicus DEM GLO-30 | Planetary Computer | yes | `flood_susceptibility` (HAND), fusion | no | |
| ESA WorldCover | Planetary Computer | adapter only | — | no | not yet used by an engine |
| Sentinel-2 L2A | Earth Search (Phase 2) | yes | `change_detection` | no | |
| GloFAS river discharge | Open-Meteo Flood API | yes (`GlofasAdapter`) | `river_discharge` | no | model output, not gauges |
| NWP forecasts (GFS, ECMWF IFS, best match) | Open-Meteo | yes (Phase 2 + `fields()`) | ATM-001, HTW-001, FIR-001 | no | |
| Archived NWP by lead day | Open-Meteo Previous Runs API | yes (`om_previous_runs`) | ATM-001 experiment | no | |
| NOAA ISD-Lite station observations | NOAA NCEI | yes (`isd_station`, `isd_lite`) | ATM-001 experiment | no | independent of NWP |
| NASA POWER (MERRA-2 / IMERG-based) | NASA LaRC | yes (Phase 2) | HTW-001 normals, DRT-001 | no | |
| NASA FIRMS (VIIRS/MODIS) | NASA | yes (Phase 2) | FIR-001 | no | server MAP_KEY |
| IBTrACS v04r01 | NOAA NCEI | yes (`IbtracsAdapter`) | CYC-001 | no | |
| ERA5 | ECMWF/Copernicus CDS | indirect (Open-Meteo historical) | not used for training | no | CDS account needed for direct access |
| GPM IMERG | NASA GES DISC | **no** | — | — | Earthdata Login required |
| MODIS / VIIRS surface reflectance, LST | NASA LP DAAC | **no** | — | — | Earthdata/AppEEARS; VCI/TCI not wired |
| SMAP soil moisture | NASA NSIDC | **no** | — | — | Earthdata Login; ERA5-Land soil moisture via Open-Meteo is available as model output |
| Landsat | USGS / Planetary Computer | **no** | — | — | not required by implemented engines |
| NOAA GFS raw GRIB | NOAA NOMADS / AWS | **no** (via Open-Meteo instead) | — | — | |
| Copernicus EMS rapid mapping | EC JRC | **no** (manual reference only) | case studies | — | no stable bulk API verified |
| Global Flood Database | Tellman et al. (2021) via Earth Engine | **no** | — | — | Earth Engine account/terms |
| SRTM | NASA | **no** (Copernicus DEM preferred) | — | — | |
| SoilGrids | ISRIC | **no** | — | — | not needed yet |
| IMD station / RSMC products | IMD | **no** | — | — | no machine-readable public API verified |

Inaccessible resources are listed in the API (`/v1/sources`, "not integrated") so the web application shows them as unavailable rather than silently missing.
