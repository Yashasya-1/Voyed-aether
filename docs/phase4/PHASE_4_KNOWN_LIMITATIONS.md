# Phase 4 — Known Limitations

## Validation
1. Flood-mapping evaluation covers Sen1Floods11 (446 GRD chips, 11 events, 2016–2019); the test score is dominated by one event (India). Whole-scene RTC performance — how the API runs — is not measured.
2. **The API's default FLD-001 method (split-based Otsu) scored test IoU 0.30 and over-mapped water 2.6× in the event holdout.** The better logistic model is bundled but not wired into the API until the GRD→RTC domain shift is checked. The ATM-001 experiment has not executed on real data (ISD-Lite source moved; fixed, re-run pending).
3. No forecast skill is claimed at any lead time; the ATM-001 MOS model is `blocked` and not applied.
4. No probabilities are issued anywhere (no calibration record exists).
5. Heatwave, wildfire, drought, cyclone and change-detection engines are software-tested only.

## Data
6. GPM IMERG, SMAP, MODIS/VIIRS reflectance and LST (VCI/TCI), Landsat, Copernicus EMS, Global Flood Database, SoilGrids and IMD station/RSMC products are not integrated.
7. Sentinel-1 RTC on Planetary Computer has no layover/shadow mask; HAND exclusion is applied only when a HAND raster is supplied (the flood job does not compute HAND automatically).
8. Open-Meteo does not report the model initialisation time; forecast lead times are measured from retrieval.
9. Open-Meteo free APIs are non-commercial (licensing doc).
10. Planetary Computer anonymous tokens are rate-limited; heavy use may receive HTTP 429.
11. Heat normals come from MERRA-2 (NASA POWER), not IMD station normals.

## Methods
12. SAR detection misses flooded vegetation and urban flooding; smooth dry surfaces can be false water without a pre-event scene.
13. HAND class breaks (5/15 m) are uncalibrated screening conventions; DEM error is comparable to them.
14. FWI is not validated for Indian fuels; no fire-spread modelling.
15. No Voyed cyclone forecasts; official forecast feeds are not ingested automatically.
16. No deep-learning segmentation (U-Net/SegFormer) — no GPU and baselines first.
17. Change detection uses a scene-relative threshold that assumes most pixels are unchanged.

## Platform
18. Earth AI jobs run inside the API process (no separate worker); a restart loses running jobs (they remain `processing` until retention or manual cancel).
19. Raster previews are shown as images beside the globe, not draped on it; vector footprints are drawn on the globe.
20. The historical heatwave reconstruction needs a date-range option (Phase 5).
21. Hosted Supabase was not exercised by the build session.
