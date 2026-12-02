# Test fixtures — provenance

Fixtures are for **offline automated tests only**. None is ever served by the running platform.

| File | Origin | Real or simulated |
|---|---|---|
| `gfz_kp_2024-05-10_12.json` | GFZ Kp JSON API, 2024-05-10T00Z–2024-05-12T21Z, values transcribed from the live response on 2026-12-02 via a read-only web tool | **Real values (transcribed)**; reference for demo D |
| `kyoto_dst_202405_excerpt.html` | WDC Kyoto provisional Dst May 2024, header and days 10–12 copied character-for-character on 2026-12-02 | **Real values (transcribed excerpt)** |
| `swpc_kp_sample.json` | Three records with the structure and values seen in the live SWPC product on 2026-12-02 | Real values (transcribed) |
| `swpc_rtsw_wind_sample.json`, `swpc_rtsw_mag_sample.json` | One record copied from the live product (2026-11-30 / 2026-12-01) + one inactive-spacecraft record | First record real; second **SIMULATED** to test filtering |
| `swpc_xray_sample.json`, `swpc_protons_sample.json`, `swpc_flares_sample.json`, `swpc_scales_sample.json` | Field names and values from live responses (2026-11-23 … 2026-12-02) | Real values (transcribed) |
| `swpc_alerts_sample.json` | Structure of the live product; message text written for the test | **SIMULATED** text |
| `open_meteo_*.json`, `nasa_power_*.json`, `firms_*.csv`, `stac_search_*.json`, `celestrak_*.json` | Structures from provider documentation; numbers invented to exercise parsing, units and missing-value handling | **SIMULATED** |

Transcribed values were read through a web-retrieval tool rather than downloaded byte-for-byte;
`scripts/run_demonstrations.py` re-fetches them live and reports any mismatch.
