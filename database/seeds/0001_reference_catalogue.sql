-- =============================================================================
-- Voyed Aether — Reference catalogue seed (safe for production)
--
-- This file contains METADATA ONLY: the catalogue of data sources and the
-- registry of scientific engines with their true development status. It
-- contains no measurements. `verified_on` is set only where an endpoint's
-- response format was actually checked; everything else is NULL and 'planned'.
-- =============================================================================

insert into public.data_sources (id, name, provider, endpoint, documentation_url, authentication, licence,
  update_frequency, data_formats, verified_on, integration_status, notes) values
('noaa-swpc-kp', 'Planetary K-index (observed, 3-hourly)', 'NOAA Space Weather Prediction Center',
  'https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json',
  'https://www.swpc.noaa.gov/products/planetary-k-index', 'none',
  'US Government work — public domain in the US; attribute NOAA SWPC', '3-hourly, ~7-day window',
  array['json'], date '2026-12-02', 'experimental',
  'Verified 2026-12-02: array of objects {time_tag, Kp, a_running, station_count}. Parser also accepts the legacy array-of-arrays layout.'),
('celestrak-gp', 'General perturbations element sets (OMM JSON)', 'CelesTrak',
  'https://celestrak.org/NORAD/elements/gp.php', 'https://celestrak.org/NORAD/documentation/gp-data-formats.php', 'none',
  'Free for use; observe CelesTrak usage policy (cache, do not poll more than needed)', 'Several times daily',
  array['json','csv','xml','kvn','tle'], date '2026-12-02', 'experimental',
  'Query form documented (GROUP/CATNR/INTDES + FORMAT). Live response not fetched from the build environment (robots/egress restrictions); verify on first deployment.'),
('noaa-swpc-solar-wind', 'Real-time solar wind (DSCOVR/ACE)', 'NOAA SWPC', null, 'https://www.swpc.noaa.gov/products/real-time-solar-wind', 'none',
  'Public domain (US Gov)', '1-minute', array['json'], null, 'planned', 'Phase 2.'),
('nasa-omniweb', 'OMNI solar wind and indices', 'NASA GSFC SPDF', null, 'https://omniweb.gsfc.nasa.gov/', 'none',
  'NASA open data', 'Hourly/1-min (latency days)', array['ascii','cdf'], null, 'planned', 'Phase 5 historical analysis.'),
('wdc-kyoto-dst', 'Dst index', 'WDC for Geomagnetism, Kyoto', null, 'https://wdc.kugi.kyoto-u.ac.jp/', 'none',
  'Check terms of use before commercial redistribution', 'Hourly (quicklook)', array['text'], null, 'planned', 'Phase 5.'),
('nasa-sdo', 'Solar Dynamics Observatory imagery', 'NASA', null, 'https://sdo.gsfc.nasa.gov/', 'none',
  'NASA open data', 'Minutes', array['jpeg','fits'], null, 'planned', 'Phase 2 solar imagery.'),
('noaa-gfs', 'Global Forecast System', 'NOAA NCEP', null, 'https://www.ncei.noaa.gov/products/weather-climate-models/global-forecast', 'none',
  'Public domain (US Gov)', '4 cycles/day', array['grib2'], null, 'planned', 'Phase 2 — subset via NOMADS/AWS Open Data, never full download.'),
('ecmwf-era5', 'ERA5 reanalysis', 'ECMWF / Copernicus C3S', null, 'https://cds.climate.copernicus.eu/', 'api_key',
  'Copernicus licence — commercial use permitted with attribution', 'Daily (≈5-day latency)', array['netcdf','grib'], null, 'planned', 'Phase 4 baselines.'),
('nasa-firms', 'Active fire detections (MODIS/VIIRS)', 'NASA FIRMS', null, 'https://firms.modaps.eosdis.nasa.gov/', 'api_key',
  'NASA open data', 'NRT (~3 h)', array['csv','json','shp'], null, 'planned', 'Phase 4 wildfire.'),
('nasa-gpm-imerg', 'GPM IMERG precipitation', 'NASA GES DISC', null, 'https://gpm.nasa.gov/data/imerg', 'earthdata_login',
  'NASA open data', '30-min (Early run ≈4 h latency)', array['hdf5','netcdf'], null, 'planned', 'Phase 4 flood.'),
('esa-sentinel-1', 'Sentinel-1 SAR', 'ESA / Copernicus Data Space', null, 'https://dataspace.copernicus.eu/', 'account',
  'Copernicus free and open licence', 'Revisit ~6–12 days', array['safe','cog'], null, 'planned', 'Phase 4 SAR flood mapping.'),
('isro-mosdac', 'MOSDAC (INSAT-3D/3DR)', 'ISRO SAC', null, 'https://www.mosdac.gov.in/', 'account',
  'Check MOSDAC data policy for commercial use', 'Half-hourly', array['hdf5'], null, 'planned', 'Phase 4 — licensing review required.'),
('openstreetmap', 'OpenStreetMap', 'OpenStreetMap contributors', null, 'https://www.openstreetmap.org/copyright', 'none',
  'ODbL 1.0 — attribution and share-alike for derived databases', 'Continuous', array['pbf','json'], null, 'planned', 'Asset context layers; do not bulk-query public Nominatim/tiles.')
on conflict (id) do update set
  name = excluded.name, endpoint = excluded.endpoint, documentation_url = excluded.documentation_url,
  verified_on = excluded.verified_on, integration_status = excluded.integration_status, notes = excluded.notes;

insert into public.scientific_models (id, name, engine, description, methodology, status, references_) values
('kp-noaa-gscale', 'Kp → NOAA G-scale classification', 'space_weather',
  'Maps an observed planetary Kp value to the NOAA geomagnetic storm scale (G1–G5).',
  'Deterministic threshold mapping as published by NOAA SWPC: Kp 5→G1, 6→G2, 7→G3, 8→G4, 9→G5 (Kp values with fractional thirds are floored to the integer Kp class before mapping).',
  'experimental', array['NOAA Space Weather Scales, https://www.swpc.noaa.gov/noaa-scales-explanation']),
('sgp4-propagation', 'SGP4 orbit propagation', 'orbital_mechanics',
  'Propagates CelesTrak/18 SDS general-perturbation element sets with the SGP4 model (Skyfield/sgp4 library).',
  'Vallado et al. (2006) SGP4 implementation via the `sgp4` package; geodetic conversion with Skyfield (WGS84). Output is a PROPAGATED ESTIMATE, not a tracking measurement.',
  'experimental', array['Vallado, Crawford, Hujsak, Kelso (2006), AIAA 2006-6753']),
('atmospheric-hazard', 'Atmospheric hazard analysis', 'atmospheric', 'Region-based hazard detection from forecast/observation grids.', null, 'planned', null),
('sar-flood-extent', 'SAR flood extent', 'earth_observation', 'Sentinel-1 change-detection flood mapping.', null, 'planned', null),
('drag-estimate', 'Preliminary atmospheric drag estimate', 'orbital_mechanics', 'Drag acceleration using user-supplied mass, area and Cd with an empirical density model.', null, 'planned', null),
('infrastructure-risk', 'Infrastructure risk engine', 'infrastructure_risk', 'Hazard × exposure × vulnerability ordinal risk with abstention.', null, 'planned', null)
on conflict (id) do update set status = excluded.status, methodology = excluded.methodology, description = excluded.description;

insert into public.model_versions (model_id, version, configuration) values
('kp-noaa-gscale', '0.1.0', '{"thresholds": {"G1": 5, "G2": 6, "G3": 7, "G4": 8, "G5": 9}}'),
('sgp4-propagation', '0.1.0', '{"library": "skyfield+sgp4", "frame": "TEME->ITRS->WGS84"}')
on conflict (model_id, version) do nothing;
