# Phase 3 — Terrestrial Exposure Engine (AETHER-EXP-E01 v0.1.0)

Code: `engines/aether_engines/exposure/terrestrial.py` (pure computation) and `services/api/app/infra_service.py` (retrieval). API: `POST /v1/infrastructure/assets/{id}/exposure` with `mode` = `current_forecast` or `historical`.

## 1. Pipeline (current and forecast)

1. **Sample the asset geometry.** AETHER-GEO-001 picks up to 25 points: lines get equally spaced points along their length, polygons get a grid.
2. **Fetch the data.** One Open-Meteo request covers all points (`forecast_multi`), for the variables relevant to the type (classification) plus those used by thresholds.
   - Past hours are labelled `model_output`. They are model analysis, not measurements.
   - Future hours are labelled `forecast`.
   - Model choice: `best_match`, `gfs` or `ecmwf`.
3. **De-duplicate grid cells.** Each sampling point takes its nearest grid cell (no interpolation). Points that resolve to the same cell are merged and the number of distinct cells is reported.
4. **Compute per variable:**
   - the current value (spatial min/mean/max at the latest analysis hour);
   - the recent-past max, min and mean;
   - the forecast max and min, with valid time and lead time from retrieval;
   - per-point values;
   - the missing-value share.
5. **Spatial worst-case series.** The maximum (or minimum for visibility and "below" limits) across sampling points at each timestamp. Thresholds are evaluated on this series, so exceedance anywhere along the asset is detected.
6. **Fires.** FIRMS detections from the last 48 h inside an expanded bbox. Geodesic distances to the asset geometry (not its centre), count within the radius, the nearest detections. Labelled satellite-derived.
7. **Hazard overlap.** Hazard geometries passed to the engine get an intersection test, an overlap fraction (area for polygons, length for lines) and a distance.
8. **Terrain.** DEM elevation at the sampling points. For lines, the mean and maximum absolute gradient between consecutive points (coarse).
9. **Airports.** When runway true headings are recorded, headwind/tailwind and crosswind components per runway direction, including gusts, labelled illustrative.

## 2. Historical exposure

NASA POWER daily values at the representative point, for up to 45 years.

- **Kind:** reanalysis (MERRA-2) and satellite-derived (CERES).
- **Variables mapped from hourly to daily:** Tmax for air temperature, daily maximum wind, precipitation, RH, radiation, surface pressure.
- **Per variable:** max (with date), min, mean, p95, p99, missing days, days above a matching "above" threshold.
- **Trend:** Theil–Sen slope per decade with its 95 % CI and the Kendall τ p-value, computed on annual means of years with at least 330 days. It requires at least 10 complete years; otherwise the trend is withheld and the reason given.

## 3. Output contract (every result)

- source dataset(s) and underlying model;
- valid times and assessment time;
- resolution;
- units (canonical);
- method (sampling description, aggregation);
- data quality (points with data, missing-value %, distinct grid cells);
- missing variables;
- warnings from the adapters;
- limitations;
- value kinds kept apart: observed, model analysis, forecast, reanalysis, satellite-derived.

## 4. Validation status

| Aspect | Evidence | Kind |
|---|---|---|
| Spatial aggregation, de-duplication, worst-case series, forecast lead time | `test_terrestrial_exposure_extended_asset` | synthetic |
| Runway components | `test_runway_components` (analytic cases) | analytic |
| Trend withheld below 10 years, trend magnitude | `test_historical_summary_trend_requires_ten_years` | synthetic |
| Units, timestamps, provenance, storage, API wiring | `test_phase3_infrastructure.py` (simulated upstream) | software |
| Real-data behaviour (Rajasthan solar, Jaipur airport, highway corridor) | Phase 3 Demonstrations A–C | **blocked in the build environment**. Run `.github/workflows/demonstrations.yml` |

## 5. Limitations

- Model grid cells are 0.11–0.25° globally and finer in regional models. Local effects are not resolved.
- Model "past hours" are analyses, not station observations. No station data are integrated.
- Model visibility is not METAR/RVR.
- Exposure is not damage: no structural conclusions are drawn.
