# Phase 3 — Execution Plan (Infrastructure Registry + Phase 2 completion)

Phase 3 in the roadmap is the **Infrastructure Registry**. Before starting it, it closes the gaps that keep Phase 2 provisional, because registry features (asset exposure to observed hazards) depend on trustworthy live data.

## Stage 0 — Close Phase 2 validation (blocking; needs your network access)

| # | Task | Exit criterion |
|---|---|---|
| 0.1 | Allow the domains in `PHASE_2_DEPLOYMENT_GUIDE.md` §2; run `scripts/check_connectivity.py --json` | All required endpoints OK; report committed |
| 0.2 | Run `scripts/run_demonstrations.py`; fix any FAIL; repeat until all PASS | Six PASS; `report.md` and `results.json` committed |
| 0.3 | Refresh the transcribed fixtures (GFZ/Kyoto) from live data if they differ; keep SIMULATED fixtures for offline CI | Demo D fixture check passes |
| 0.4 | Update `PHASE_2_SCIENTIFIC_VALIDATION.md` and `PHASE_2_FINAL_VERDICT.md` with the real results | Verdicts re-graded with evidence |
| 0.5 | Apply `supabase_phase2_upgrade.sql` to the live project; confirm sign-in works (resolve the outstanding "Sign-in failed" report) | Super admin reaches Mission Control on the deployed site |

## Stage 1 — Phase 2 debt (engineering)

1. Upload job outputs to the `scientific-rasters` bucket with signed URLs; remove the local-cache dependence.
2. Schedule `apply_retention()` via `pg_cron`; add an admin view of retention runs.
3. Migrate the Phase 1 Kp and orbital routes onto the adapter layer; delete `upstream.py`.
4. Add a durable job queue: Postgres `analysis_jobs` polling by the existing worker when a host is available, with the in-process executor kept as fallback.
5. Replace the Starlette TestClient with the httpx2-compatible client.

## Stage 2 — India-relevant data gaps

1. NASA Earthdata Login (free): GPM IMERG half-hourly/daily precipitation for India; MODIS/VIIRS LST. Token is held only in the API environment.
2. Himawari-9 (NOAA AWS Open Data) true-colour/IR tiles clipped to India. Review MOSDAC INSAT-3D/3DR terms in writing before any use.
3. Station ground truth: NOAA GSOD (open) for Indian stations, to validate POWER/ERA5 Tmax and rainfall, with per-station bias statistics.
4. Replace or licence Open-Meteo before any commercial pilot.

## Stage 3 — Infrastructure Registry (roadmap Phase 3)

| Feature | Tests |
|---|---|
| Asset create/edit with PostGIS points and polygons (boundaries), validation of geometry and CRS | CRUD + RLS per table |
| Specifications and vulnerabilities as structured, versioned records | RLS, audit log entries |
| Satellite profiles linked to `satellite_catalogue` (NORAD ID) with element-age warnings | Link integrity tests |
| CSV/GeoJSON import with row-level error report (no partial silent import) | Import fixtures incl. malformed rows |
| Exposure view: which assets lie inside an ENV-001 detection AOI, FIRMS cluster or Sentinel-2 AOI (observational overlay only, no risk score) | Spatial-join tests with known geometries |

**Constraint carried forward:** no infrastructure safety judgments or risk probabilities until the Phase 6 methodology is validated. Exposure is shown as spatial coincidence with observed or forecast conditions, and is labelled as such.

## Resources & budget

Zero-budget remains feasible for Stages 0–3. The free Render instance needs `MAX_CONCURRENT_JOBS=1`. Earthdata, GSOD and Himawari are free. The only expected paid items are for a commercial launch: Open-Meteo licence or replacement, Vercel Pro, and Supabase Pro.

## Definition of done for Phase 3

All Stage 0 items PASS with committed evidence. Registry CRUD and RLS tests pass. Import is validated on malformed input. Exposure overlay is tested with known geometries. Docs follow the Phase 2 pattern: audit, test results, limitations and verdict.
