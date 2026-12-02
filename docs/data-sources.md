# Scientific data sources

> **Phase 2 update:** the authoritative, code-generated source list is [phase2/PHASE_2_DATA_SOURCE_CATALOGUE.md](phase2/PHASE_2_DATA_SOURCE_CATALOGUE.md); licensing in [phase2/PHASE_2_DATA_LICENSING.md](phase2/PHASE_2_DATA_LICENSING.md). This page describes Phase 1.

Status legend: **experimental** = integrated and unit-tested, not yet validated; **planned** = catalogued, not integrated.
"Verified" means a person checked the endpoint/format on that date. The same catalogue is seeded into
`public.data_sources` and shown under Administration → Data Sources.

## Integrated in Phase 1

### NOAA SWPC — Planetary K-index
- **Endpoint:** `https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json`
- **Verified:** 2026-12-02. Current format is an array of objects
  `{time_tag, Kp, a_running, station_count}`; the parser also accepts the legacy array-of-arrays.
- **Auth:** none. **Licence:** US Government work. **Cadence:** 3-hourly Kp, ~7-day window.
- **Caveats:** real-time Kp is a provisional estimate; the definitive Kp is published by GFZ Potsdam.
- **Platform handling:** 15-min cache, 6-h staleness threshold, invalid rows rejected and counted.

### CelesTrak — GP element sets (OMM JSON)
- **Endpoint:** `https://celestrak.org/NORAD/elements/gp.php?GROUP=<group>&FORMAT=json`
- **Verified:** query form and formats from CelesTrak's documentation (2026-12-02). The live response
  could not be fetched from the build environment (egress restrictions), so the first deployment must
  confirm it (`/space/orbital-monitoring`).
- **Auth:** none. **Usage:** observe the CelesTrak usage policy; do not re-download unchanged data.
- **Platform handling:** curated groups only, ≤40 objects, 2-h cache, element-age warnings.

## Planned (to be verified in their phase)

| Source | Phase | Purpose | Access notes to verify |
|---|---|---|---|
| NOAA SWPC solar wind (DSCOVR/ACE) | 2 | Plasma, IMF | Public JSON products |
| NASA SDO | 2 | Solar imagery | Public; image licence/attribution |
| NOAA GOES (X-ray, protons) | 2 | Flares, SEP | Public JSON products |
| WDC Kyoto Dst | 5 | Ring-current index | Terms of use for redistribution |
| NASA OMNIWeb | 5 | Historical solar wind & indices | Public; latency of days |
| NOAA GFS | 2 | NWP forecasts | Subset via NOMADS/AWS Open Data; never full grids |
| ECMWF ERA5 | 4 | Reanalysis baseline | Copernicus CDS account + licence |
| NASA FIRMS | 4 | Active fire | Free MAP_KEY |
| NASA GPM IMERG | 4 | Precipitation | Earthdata Login |
| NASA MODIS / VIIRS | 4 | Land surface, fire | Earthdata Login |
| ESA Sentinel-1/2 | 4 | SAR flood, optical | Copernicus Data Space account |
| ISRO MOSDAC | 4 | INSAT products | Account; commercial-use review needed |
| OpenStreetMap | 3 | Asset context | ODbL; do not bulk-query public Nominatim/tiles |

For every planned source, the integration checklist is: official endpoint, authentication, licence and
commercial terms, resolution, update frequency, latency, formats, availability, rate limits and
compute/storage cost. Record the outcome in `database/seeds/0001_reference_catalogue.sql`.
