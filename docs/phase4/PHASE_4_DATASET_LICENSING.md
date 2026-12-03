# Phase 4 — Dataset Licensing and Commercial Restrictions

Not legal advice. Licences were read from the providers' published terms as summarised in each adapter's `SourceInfo`; confirm before commercial launch.

| Dataset | Licence / terms | Commercial use | Attribution required | Restriction that affects Voyed |
|---|---|---|---|---|
| Sen1Floods11 | CC BY 4.0 | yes | Bonafilia et al. (2020) | none beyond attribution |
| Copernicus Sentinel-1/-2 | Copernicus free, full and open data policy | yes | "Contains modified Copernicus Sentinel data [year]" | — |
| Sentinel-1 RTC on Planetary Computer | Data: Copernicus terms; service: Planetary Computer terms of use | data yes; service terms apply | as above + Catalyst RTC processing | anonymous SAS tokens are rate-limited (HTTP 429 possible) |
| JRC Global Surface Water | CC BY 4.0 | yes | Pekel et al. (2016) *Nature* 540 | — |
| Copernicus DEM GLO-30 | Copernicus DEM licence (free, incl. commercial) | yes | © DLR e.V. / © Airbus Defence and Space GmbH, provided under COPERNICUS by the EU and ESA | — |
| ESA WorldCover | CC BY 4.0 | yes | ESA WorldCover project | — |
| Open-Meteo APIs (forecast, previous runs, flood, elevation) | data CC BY 4.0; **free API non-commercial** | **paid Open-Meteo plan needed** | Open-Meteo.com (+ underlying model providers) | **blocking for a commercial launch on the free tier** |
| GloFAS | CC BY 4.0 (Copernicus EMS) | yes (data); API tier as Open-Meteo | Copernicus EMS — GloFAS | as above |
| NOAA ISD / ISD-Lite | US Government work | yes, but some non-US station data are WMO Resolution 40 "additional data" with redistribution conditions | NOAA NCEI | Indian station data: check WMO Res. 40 conditions before redistribution |
| IBTrACS | Public domain (NOAA) | yes | Knapp et al. (2010) | — |
| NASA POWER | NASA open data | yes | NASA LaRC POWER Project | — |
| NASA FIRMS | NASA open data | yes | NASA FIRMS | MAP_KEY rate limits |
| scikit-learn, skops, NumPy, SciPy, rasterio, shapely | BSD / MIT | yes | — | — |
| CFS `cffdrs_py` | GPL-2 | — | — | used only as a read reference to cross-check equations; no GPL code is distributed or executed |
| GraphCast / Pangu-Weather weights | non-commercial (CC BY-NC-SA 4.0 / non-commercial terms) | **no** | — | not used |

## Actions before commercial use

1. Move Open-Meteo calls to a commercial plan or a self-hosted Open-Meteo instance (open-source, AGPL — legal review required), or to ECMWF/NOAA open data directly.
2. Review WMO Resolution 40 conditions for any non-US station data shown to customers.
3. Keep the attribution strings from `SourceInfo` visible in the UI and in exports (already shown in provenance blocks).
