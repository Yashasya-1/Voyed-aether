# Phase 2 — Data Source Catalogue

Generated from the adapter registry (`engines/aether_ingest/__init__.py` → `SourceInfo`), so this page and the code cannot drift. Licence notes are in `PHASE_2_DATA_LICENSING.md`; network allow-list in `PHASE_2_DEPLOYMENT_GUIDE.md` §2.

**Verification status (2026-12-02):** every integrated endpoint was checked against the provider's official documentation and, where reachable from the research tool, a live response sample. **None could be reached from the build workspace** (agent proxy 403 for every scientific host — see `connectivity_report_buildenv.json`). Adapters are therefore exercised offline against labelled fixtures; live verification happens when you run `scripts/check_connectivity.py` and `scripts/run_demonstrations.py` on a networked machine.

## 1. Integrated sources (9)

| ID | Provider | Dataset | Underlying system | Variables | Update / latency | Resolution | Credentials |
|---|---|---|---|---|---|---|---|
| `noaa-swpc` | NOAA Space Weather Prediction Center | SWPC JSON products | Kp: NOAA estimate from a real-time subset of ground magnetometers. Solar wind/IMF: L1 monitors (source field e.g. SOLAR1, ACE; 'active' marks the operational spacecraft). X-ray/protons: GOES-R series primary satellite. | `kp_index`, `solar_wind_speed`, `proton_density`, `proton_temperature`, `imf_bt`, `imf_bz_gsm`, `xray_flux_long`, `xray_flux_short`, `proton_flux_ge10mev` | 1 min (solar wind, GOES) to 3 h (Kp); minutes | global indices / L1 point / geostationary | none (none) |
| `gfz-kp` | GFZ German Research Centre for Geosciences, Potsdam | Geomagnetic Kp index since 1932 | 13 subauroral geomagnetic observatories; definitive Kp is the official index | `kp_index` | nowcast: ~hourly; definitive: monthly; definitive values ~1 month | 3-hourly, planetary | none (none) |
| `wdc-kyoto-dst` | World Data Center for Geomagnetism, Kyoto | Hourly equatorial Dst (final / provisional / real-time) | Four low-latitude magnetometer stations (Hermanus, Kakioka, Honolulu, San Juan) | `dst_index` | hourly (real-time); real-time ~1 h; provisional months; final years | hourly, global | none (none) |
| `nasa-sdo` | NASA Goddard Space Flight Center (SDO mission) | AIA and HMI latest browse images (JPEG) | Solar Dynamics Observatory: AIA EUV/UV imagers and HMI | — | ~15 min browse images; minutes | up to 4096 px full disk | none (none) |
| `celestrak-gp` | CelesTrak | GP data (OMM JSON) | US Space Force 18th/19th SDS tracking network element sets, redistributed by CelesTrak | — | several times per day; hours | per object | none (none) |
| `open-meteo` | Open-Meteo.com | NWP forecasts (GFS, ECMWF IFS, best-match) and ERA5 historical reanalysis | Numerical weather prediction models (not observations); historical API uses ECMWF ERA5/ERA5-Land reanalysis | `air_temperature_2m`, `surface_temperature`, `pressure_msl`, `surface_pressure`, `relative_humidity_2m`, `dew_point_2m`, `precipitation`, `wind_speed_10m`, `wind_direction_10m`, `wind_gusts_10m`, `cloud_cover`, `visibility`, `shortwave_radiation`, `cape`, `soil_moisture_surface` | model dependent (GFS 6-hourly); hours (forecast); ~5 days (ERA5) | model grid 0.1°–0.25° | none (none) |
| `nasa-power` | NASA Langley Research Center (POWER project) | POWER Daily API (community RE) | Meteorology: NASA GMAO MERRA-2 reanalysis (GEOS FP-IT for recent days). Solar: CERES SYN1deg / FLASHFlux satellite products. 0.5°×0.625° grid. | `air_temperature_2m`, `air_temperature_2m_max`, `air_temperature_2m_min`, `dew_point_2m`, `surface_temperature`, `relative_humidity_2m`, `precipitation`, `surface_pressure`, `wind_speed_10m`, `wind_speed_10m_max`, `shortwave_radiation`, `soil_wetness_surface` | daily; met: several days (FP-IT); solar: ~7 days (FLASHFlux) | 0.5° × 0.625° | none (none) |
| `nasa-firms` | NASA LANCE / FIRMS | VIIRS 375 m and MODIS 1 km active fire / thermal anomaly detections (NRT) | Satellite thermal-anomaly retrievals from VIIRS (Suomi NPP, NOAA-20/21) and MODIS (Terra/Aqua) — not ground-confirmed fires | `active_fire` | per satellite overpass; ~3 h (NRT) | 375 m (VIIRS) / 1 km (MODIS) | FIRMS_MAP_KEY (Free MAP_KEY requested by email from FIRMS) |
| `earth-search-s2` | Element 84 Earth Search on AWS Open Data | sentinel-2-l2a (Cloud-Optimised GeoTIFF) | ESA Copernicus Sentinel-2A/B/C MSI, Level-2A surface reflectance (Sen2Cor) | `reflectance` | revisit ~5 days; hours to a day | 10 m (red/green/NIR), 20 m (SCL) | none (none) |

### Notes per source

- **noaa-swpc** — docs: https://www.swpc.noaa.gov/products-and-data; formats: json; domains: `services.swpc.noaa.gov`. 
- **gfz-kp** — docs: https://kp.gfz.de/en/data; formats: json; domains: `kp.gfz.de`. 
- **wdc-kyoto-dst** — docs: https://wdc.kugi.kyoto-u.ac.jp/dstdir/; formats: html (fixed-width text); domains: `wdc.kugi.kyoto-u.ac.jp`. 
- **nasa-sdo** — docs: https://sdo.gsfc.nasa.gov/data/; formats: jpeg; domains: `sdo.gsfc.nasa.gov`. Browse JPEGs are processed for display; they are not calibrated science data (use FITS/JSOC for quantitative work).
- **celestrak-gp** — docs: https://celestrak.org/NORAD/documentation/gp-data-formats.php; formats: json, csv, xml, kvn, tle; domains: `celestrak.org`. The 'active' group is ~10,000 objects; Voyed only returns filtered, bounded subsets.
- **open-meteo** — docs: https://open-meteo.com/en/docs; formats: json; domains: `api.open-meteo.com`, `archive-api.open-meteo.com`, `geocoding-api.open-meteo.com`. Free tier: <10,000 calls/day, 5,000/hour, 600/minute.
- **nasa-power** — docs: https://power.larc.nasa.gov/docs/services/api/temporal/daily/; formats: json, csv; domains: `power.larc.nasa.gov`. Daily values from 1981 — suitable for climatology baselines (≥30 years).
- **nasa-firms** — docs: https://firms.modaps.eosdis.nasa.gov/api/; formats: csv; domains: `firms.modaps.eosdis.nasa.gov`. Rate limit per MAP_KEY (transactions per 10 minutes). Day range 1–10.
- **earth-search-s2** — docs: https://element84.com/earth-search/; formats: cog; domains: `earth-search.aws.element84.com`, `sentinel-cogs.s3.us-west-2.amazonaws.com`. 

## 2. Sources named in the Phase 2 brief but NOT integrated

| ID | Name | Provider | Blocker |
|---|---|---|---|
| `nasa-gpm-imerg` | GPM IMERG precipitation | NASA GES DISC | Requires NASA Earthdata Login (free account); deferred until credentials exist |
| `nasa-modis-viirs-lst` | MODIS/VIIRS land surface temperature & vegetation | NASA LP DAAC | Requires Earthdata Login |
| `esa-sentinel-1` | Sentinel-1 SAR | ESA / Copernicus | Phase 4 (flood mapping); SAR processing not in Phase 2 scope |
| `noaa-goes-abi` | GOES ABI imagery | NOAA (AWS Open Data) | No coverage of India; Himawari/INSAT preferred — deferred |
| `eumetsat` | Meteosat imagery | EUMETSAT | Account and data-policy review required |
| `himawari` | Himawari-9 imagery | JMA (via NOAA AWS Open Data) | Deferred: large full-disk files; Phase 3 candidate for India coverage |
| `ecmwf-cds` | Copernicus Climate Data Store (ERA5 native) | ECMWF / C3S | Account + licence acceptance; ERA5 accessed via Open-Meteo archive instead (non-commercial) |
| `isro-mosdac` | MOSDAC / INSAT-3D/3DR | ISRO SAC | Registration and data-policy approval required; commercial use unclear |
| `nasa-omniweb` | OMNI solar wind (historical) | NASA GSFC SPDF | Deferred to Phase 5 historical analysis |
| `soho` | SOHO LASCO/EIT | ESA/NASA | Deferred; SDO covers Phase 2 imagery needs |

## 3. Observation kinds

Every value carries an `ObservationKind` so model output is never presented as an observation:

| Kind | Used for |
|---|---|
| `direct_observation` | L1 solar-wind plasma/IMF, GOES X-ray & protons, Kp/Dst inputs |
| `satellite_derived` | FIRMS thermal anomalies, POWER CERES radiation, Sentinel-2 L2A reflectance |
| `model_output` | Open-Meteo past hours (analysis/short-range model fields) |
| `forecast` | Open-Meteo future hours, SWPC Kp forecast |
| `reanalysis` | ERA5 (Open-Meteo archive), MERRA-2 (POWER meteorology) |
| `derived_index` | Kp, Dst, NDVI, NDWI |
| `simulated` | test fixtures only — never served by the API |

Geomagnetic indices also carry `IndexStatus`: `realtime_estimate` (SWPC Kp, Kyoto real-time Dst), `provisional`, `definitive` (GFZ definitive Kp, Kyoto final Dst).
