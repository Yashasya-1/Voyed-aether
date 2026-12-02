# Phase 2 — Data Licensing & Commercial Restrictions

Not legal advice. Statements below are taken from each provider's published terms as found on 2026-12-02 and must be re-checked before commercial launch.

| Source | Licence | Commercial use | Required attribution |
|---|---|---|---|
| `noaa-swpc` | US Government work — public domain in the US | Permitted; attribute NOAA SWPC | Data: NOAA Space Weather Prediction Center |
| `gfz-kp` | CC BY 4.0 (GFZ data policy) — verify citation requirements | Permitted under CC BY 4.0 with attribution | Matzka et al. (2021), Kp index, GFZ Data Services, doi:10.5880/Kp.0001 |
| `wdc-kyoto-dst` | WDC Kyoto data policy — free for scientific use; check terms before commercial redistribution | Review WDC Kyoto terms before commercial redistribution | Nose, M., Iyemori, T., Sugiura, M., Kamei, T. (2015), Geomagnetic Dst index, doi:10.17593/14515-74000 |
| `nasa-sdo` | NASA imagery — generally not copyrighted; follow SDO data rules and credit NASA/SDO and the AIA/HMI science teams | Generally permitted with credit; NASA logo use restricted | Courtesy of NASA/SDO and the AIA, EVE, and HMI science teams |
| `celestrak-gp` | Free use; observe the CelesTrak usage policy | Permitted with attribution; do not re-download unchanged data | Orbital data: CelesTrak (celestrak.org) |
| `open-meteo` | Data CC BY 4.0; free API for non-commercial use only | NOT permitted on the free API — requires an Open-Meteo paid plan | Weather data by Open-Meteo.com (CC BY 4.0) |
| `nasa-power` | NASA open data — no restrictions; acknowledgement requested | Permitted | Data: NASA Langley Research Center POWER Project |
| `nasa-firms` | NASA open data; cite FIRMS | Permitted with citation | NASA FIRMS (doi:10.5067/FIRMS/VIIRS/VNP14IMGT_NRT.002) |
| `earth-search-s2` | Copernicus Sentinel data — free, full and open (Sentinel Data Legal Notice); attribution required | Permitted with attribution | Contains modified Copernicus Sentinel data [year] |
## Blocking findings for a commercial product

1. **Open-Meteo free API is non-commercial only.** The data is CC BY 4.0, but the free endpoint (fewer than 10,000 calls/day) may not be used commercially. Voyed currently uses it for the atmosphere point and grid endpoints, the ERA5 archive cross-check, and geocoding. Before any paid launch, pick one of these:
   - buy an Open-Meteo API plan;
   - self-host Open-Meteo (open source, AGPL server code);
   - go directly to NOAA NOMADS GFS and Copernicus CDS ERA5. This needs a CDS account and acceptance of the licence, and the GRIB/NetCDF readers in `raster.py` already support those formats.
   The UI labels every Open-Meteo panel with the attribution and the "non-commercial" restriction.
2. **Vercel Hobby plan is non-commercial only** (from the Phase 1 finding). Commercial use needs Vercel Pro or another host.
3. **WDC Kyoto Dst** is free for scientific use. Commercial redistribution of the index needs a review of WDC terms. Voyed displays Dst with its citation and does not resell it.
4. **Supabase Free default SMTP** only sends to project team members. Real user invitations need custom SMTP. This is operational, not a data-licence issue, but it blocks onboarding.

## Attribution implementation

- Every API response from `science_v2` includes `provenance.licence` and `provenance.attribution`. They come from `SourceInfo` and are written into the `ingestion_runs` and `analysis_results` records.
- `SourceFooter` in the web app renders the attribution under each panel.
- Sentinel-2 outputs embed "Contains modified Copernicus Sentinel data <year>" in GeoTIFF tags and in `meta.json`.
- GFZ Kp citation: Matzka, J., Bronkalla, O., Tornow, K., Elger, K. & Stolle, C. (2021), *Geomagnetic Kp index*, V. 1.0, GFZ Data Services, doi:10.5880/Kp.0001.
- Kyoto Dst citation: Nose, M., Iyemori, T., Sugiura, M. & Kamei, T. (2015), doi:10.17593/14515-74000.

## Not integrated, and why licensing matters there

| Source | Licence / access issue |
|---|---|
| NASA Earthdata (GPM IMERG, MODIS, VIIRS LST) | Open data, but downloads need a free Earthdata Login and a bearer token (`EARTHDATA_TOKEN`). |
| Copernicus CDS (native ERA5) | Free account and per-dataset licence acceptance. Attribution "Contains modified Copernicus Climate Change Service information". |
| EUMETSAT | Account; some products have tiered/commercial data-policy conditions. |
| ISRO MOSDAC | Registration and approval; redistribution and commercial terms are not clearly published, so it is treated as **not permitted** until confirmed in writing. |
| NASA FIRMS | Open; needs a free `MAP_KEY` and has per-key rate limits. Integrated, but inactive until you set the key. |
