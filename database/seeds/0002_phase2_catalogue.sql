-- Phase 2 reference catalogue (metadata only; safe for production).
-- verified_on = date the response FORMAT was checked against official documentation or a live response.
-- Operational status is NEVER taken from this table: it is derived from successful rows in ingestion_runs.

insert into public.data_sources (id, name, provider, endpoint, documentation_url, authentication, licence, update_frequency, data_formats, verified_on, integration_status, notes) values
('noaa-swpc', 'SWPC real-time products (Kp, solar wind, IMF, GOES X-ray/protons, flares, alerts, scales)', 'NOAA SWPC', 'https://services.swpc.noaa.gov/',
  'https://www.swpc.noaa.gov/products-and-data', 'none', 'US Government work (public domain in the US)', '1 min – 3 h', array['json'], date '2026-12-02', 'experimental',
  'Formats verified against live responses 2026-12-02. Kp is a real-time estimate; solar wind/IMF from the active L1 spacecraft.'),
('gfz-kp', 'Kp index (definitive/nowcast)', 'GFZ Potsdam', 'https://kp.gfz.de/app/json/', 'https://kp.gfz.de/en/data', 'none', 'CC BY 4.0 — cite Matzka et al. 2021',
  '3-hourly; definitive monthly', array['json'], date '2026-12-02', 'experimental', 'Official definitive Kp; used for historical classification (demo D).'),
('wdc-kyoto-dst', 'Dst index', 'WDC for Geomagnetism, Kyoto', 'https://wdc.kugi.kyoto-u.ac.jp/', 'https://wdc.kugi.kyoto-u.ac.jp/dstdir/', 'none',
  'WDC Kyoto policy — check before commercial redistribution', 'hourly', array['html'], date '2026-12-02', 'experimental', 'Final → provisional → real-time fallback.'),
('nasa-sdo', 'SDO latest AIA/HMI images', 'NASA GSFC (SDO)', 'https://sdo.gsfc.nasa.gov/assets/img/latest/', 'https://sdo.gsfc.nasa.gov/data/', 'none',
  'NASA imagery; credit NASA/SDO and AIA/HMI teams', '~15 min', array['jpeg'], date '2026-12-02', 'experimental', 'Browse images, not calibrated science data.'),
('open-meteo', 'Open-Meteo forecast (GFS, ECMWF IFS, best-match) and ERA5 archive', 'Open-Meteo.com', 'https://api.open-meteo.com/v1/', 'https://open-meteo.com/en/docs',
  'none', 'CC BY 4.0; free API non-commercial only', 'model dependent', array['json'], date '2026-12-02', 'experimental',
  'Model output, not observations. Commercial use requires a paid plan.'),
('nasa-power', 'NASA POWER daily point data', 'NASA LaRC POWER', 'https://power.larc.nasa.gov/api/temporal/daily/point', 'https://power.larc.nasa.gov/docs/', 'none',
  'NASA open data', 'daily (several days latency)', array['json'], date '2026-12-02', 'experimental', 'MERRA-2 reanalysis + CERES satellite radiation; climatology baseline since 1981.'),
('earth-search-s2', 'Sentinel-2 L2A via Earth Search STAC', 'Element 84 / AWS Open Data', 'https://earth-search.aws.element84.com/v1', 'https://element84.com/earth-search/', 'none',
  'Copernicus Sentinel data — free and open, attribution required', '~5-day revisit', array['cog'], date '2026-12-02', 'experimental', 'Regional windowed reads only.')
on conflict (id) do update set name = excluded.name, endpoint = excluded.endpoint, documentation_url = excluded.documentation_url, licence = excluded.licence,
  verified_on = excluded.verified_on, integration_status = excluded.integration_status, notes = excluded.notes;

update public.data_sources set integration_status = 'experimental', authentication = 'api_key (FIRMS MAP_KEY)',
  notes = 'Adapter implemented; requires FIRMS_MAP_KEY on the API server. Not verified live (no key in build environment).'
where id = 'nasa-firms';

insert into public.scientific_models (id, name, engine, description, methodology, status, references_) values
('AETHER-ENV-001', 'Environmental intelligence (initial)', 'atmospheric', 'Seasonal-percentile heat, IMD rainfall categories, Beaufort wind, standardized pressure anomalies, FIRMS thermal anomalies, Theil–Sen trends.',
  'Threshold and statistical methods with explicit abstention when the reference period is < 10 years. No confidence percentages.', 'experimental',
  array['Perkins & Alexander (2013) J. Climate 26:4500', 'IMD heat-wave and rainfall category definitions', 'Sen (1968) JASA 63:1379']),
('AETHER-SW-001', 'Space weather intelligence (initial)', 'space_weather', 'NOAA G/S/R scales, Gonzalez et al. southward-Bz criteria, solar wind speed conventions, official SWPC alerts.',
  'Official thresholds; impacts are general, not asset-specific.', 'experimental', array['NOAA Space Weather Scales', 'Gonzalez et al. (1994) JGR 99:5771']),
('eo-spectral-indices', 'Sentinel-2 NDVI / NDWI', 'earth_observation', 'Cloud-masked (SCL) NDVI and McFeeters NDWI on regional windows.',
  'NDVI (Rouse 1974); NDWI (McFeeters 1996). Indices alone do not classify floods or damage.', 'experimental', array['McFeeters (1996) IJRS 17:1425'])
on conflict (id) do update set status = excluded.status, methodology = excluded.methodology, description = excluded.description;

insert into public.model_versions (model_id, version, configuration) values
('AETHER-ENV-001', '0.2.0', '{"heat_percentile": 90, "window_days": 7, "min_consecutive_days": 3, "min_reference_years": 10, "pressure_abs_z": 2.5, "beaufort_near_gale_m_s": 13.9}'),
('AETHER-SW-001', '0.2.0', '{"bz_intense_nT": -10, "bz_intense_hours": 3, "bz_moderate_nT": -5, "bz_moderate_hours": 2, "sw_elevated_km_s": 500, "sw_high_km_s": 700}'),
('eo-spectral-indices', '0.2.0', '{"scl_valid_classes": [4,5,6,7,11], "ndwi": "mcfeeters"}')
on conflict (model_id, version) do nothing;

insert into public.data_retention_policies (table_name, retain_days, only_unsaved) values
('environmental_observations', 90, false), ('ingestion_runs', 30, false), ('data_quality_reports', 30, false),
('forecasts', 30, false), ('scientific_datasets', 14, false), ('analysis_jobs', 30, true)
on conflict (table_name) do nothing;
