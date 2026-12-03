# Phase 4 — Historical Case Studies

Catalogue: `GET /v1/earth-ai/case-studies`; page `/earth/historical-events` (each case loads the matching engine with region and dates pre-filled). Rule: historical forecast experiments use only information available at the issue time; reanalysis is never presented as an operational forecast.

| Case | Hazard | Data availability | Status |
|---|---|---|---|
| **Spain (Murcia/Valencia) DANA floods, Sept 2019** | flood | Sentinel-1 17 Sept 2019 (descending, relative orbit 110) + independent Sentinel-2 hand label 18 Sept (Sen1Floods11) | **Executed** — see below |
| Kerala floods, Aug 2018 | flood | Sentinel-1A/B via Planetary Computer; Copernicus EMS EMSR296 products for manual comparison | ready; blocked here (Planetary Computer unreachable) |
| Assam floods, June 2022 | flood | Sentinel-1A only (S1B failed Dec 2021, 12-day revisit); GloFAS discharge for the Brahmaputra | ready; blocked here |
| Pakistan floods, Aug–Sep 2022 | flood | Sentinel-1; UNOSAT/Copernicus products for manual comparison | ready; blocked here |
| Cyclone Amphan, May 2020 | tropical cyclone | IBTrACS NI (IMD best track) | ready; blocked here (NCEI unreachable) |
| Cyclone Biparjoy, June 2023 | tropical cyclone | IBTrACS NI | ready; blocked here |
| NW India heatwave, May–June 2024 | heat | NASA POWER / reanalysis; IMD station records not ingested | partially supported — the heatwave job evaluates recent and forecast days only; a historical date-range option is Phase 5 |
| Australian / Canadian wildfire seasons | wildfire | FIRMS archive requires the archive API (not wired) | not selected |

## Spain 2019 reconstruction (executed)

Timeline: a cut-off low (DANA) produced extreme rainfall over south-east Spain on 12–13 Sept 2019; the Sentinel-1 acquisition used here is from 17 Sept, i.e. the later, receding stage; the reference label is from Sentinel-2 on 18 Sept. Result with FLD-001 default settings: IoU 0.583, precision 0.823, recall 0.666, detected water area 19 % below the reference. Failure modes visible in the error map: missed water in narrow and vegetated areas (recall), a few dark smooth fields detected as water (false alarms). The reconstruction covers one 5 × 5 km chip only; it does not reconstruct the event's peak extent.
