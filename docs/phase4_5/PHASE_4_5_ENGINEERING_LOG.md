# Phase 4.5 — Engineering and Scientific Decision Log

Decisions recorded as they were made, with the evidence behind each. The newest entries are at the bottom.

## 2026-12-03

1. **Pre-registration before experiments.** The FLD-001 promotion criteria (C1–C8, `PHASE_4_5_MODEL_PROMOTION_CRITERIA.md`) and the versioned Sentinel-1 preprocessing specification were committed (commit `c015add`) before any Phase 4.5 flood experiment existed.

2. **Root cause of "the better model can't be used".** The learned models were trained on Sen1Floods11 chips, which carry Google Earth Engine `COPERNICUS/S1_GRD` backscatter. That data has had thermal-noise removal, radiometric calibration and orthorectification with SRTM-30, and is in dB, with no terrain flattening. The API reads Planetary Computer `sentinel-1-rtc`, which is terrain-corrected γ° in linear power with nodata −32768 (STAC collection description). On flat terrain, γ° ≈ σ°/cos θ, an offset of about +0.6 to +1.6 dB across the IW swath; slopes add terrain-dependent terms.
   - **Decision:** no conversion in the API. Models declare an `input_schema`. `check_compatibility` refuses mismatched inputs, and the reason is reported in every flood result (`model.not_applied_reasons`).
   - **Decision:** to obtain a model the API *can* use, `fld001_v2` re-reads the same acquisitions from Planetary Computer RTC onto each chip's grid, matched by date and relative orbit, and trains and evaluates in that domain.

3. **Decimation is also an incompatibility.** The API reads large areas at reduced resolution. That changes speckle statistics and the texture features. Models declare `max_pixel_spacing_m` (default 12 m), and a coarser effective spacing is refused.

4. **Artefacts must ship with the package.** Registry paths are repository-relative, and the API container installs the engines as a package. Package data was added, and `resolve_artefact_path` resolves both layouts to the same SHA-256-verified file.

5. **Durable jobs use PostgreSQL, not a new service.** The design uses `claim_analysis_jobs` (FOR UPDATE SKIP LOCKED, leases), `heartbeat_analysis_job` (lease extension plus cancellation detection), `recover_expired_analysis_jobs` (requeue while `attempts < max_attempts`, otherwise an explicit "Interrupted" failure), and a generated `dedupe_key` with a partial unique index.
   - **Honest limit:** jobs run only while the API process runs. Queued jobs wait while the Render free instance sleeps, and nothing is kept awake artificially.
   - **Fallback:** if the database lacks these functions (upgrade not applied), the API runs the Phase 4 in-process mode and reports `jobs.mode = "legacy"` in `/v1/system/status`.

6. **Idempotent retries.** Before a retry (attempt > 1), outputs a previous attempt may have written are deleted (results, detections, hazard events, exposure, predictions, forecast records). Results are written once, at completion.

7. **Security fix found while testing.** Policy `0100` grants execute on *all* public functions to `authenticated`, which silently re-opened the worker-only queue functions to users. `0140` now revokes them explicitly, and test J03 checks this.

8. **Test-harness fidelity fix.** The PostgREST shim passed every JSON array as `jsonb`, while PostgREST converts by the declared parameter type. A first attempt to fix it broke `register_asset(thresholds jsonb)` with an empty list; the final fix uses the declared argument types. This is test-only code, but without the fix the job queue could not be tested truthfully.

9. **Weather experiment bug (would have hidden results).** The "unseen stations" comparison required every method to be defined, and station climatology is undefined at stations never seen in training. The comparison would therefore have been empty. Methods that are undefined for the whole subset are now reported as `not_applicable`, and a regression test covers this.

10. **ISD-Lite ends 24 Aug 2025.** NOAA moved the files to the NODD bucket on AWS (NCEI answers 301), and ISD is superseded. The weather experiment periods are therefore train 2024, validate Jan–Mar 2025 and test Apr–23 Aug 2025. The test period includes the monsoon onset, which is disclosed as a seasonal shift.

11. **Heatwave reference = IMD observed spells only.** Only "have been prevailing since …" statements from IMD press releases are used; warnings and forecasts are excluded. The reference is not fully independent, because IMD and ISD share station observations; the comparison tests the implementation of the criteria.

12. **Wildfire reference = MODIS MCD64A1.** It is partly dependent on MODIS active fires by construction, and is reported as a consistency check, not independent accuracy. No FIRMS key is needed (Planetary Computer MOD14A1).

13. **Haversine vs WGS84.** Spherical distances differ from WGS84 geodesics by up to ≈ 0.55 %, measured at 0.52 %. That is at most 8 m at the 1.5 km matching distance. The expectation was corrected from an initial 0.5 % assumption.

## 2026-12-03 — Phase 4.6 (UI redesign), recorded alongside 4.5

14. **One state vocabulary for 4.5 and 4.6.** Loading, empty, error, cold-start and job states are implemented once (`components/system/states.tsx`), and the durable queue's *retrying* and *interrupted* states feed the UI directly. Cold start (502/504/network) gets a bounded automatic retry: 5→20 s steps within a 120 s budget, then a manual retry. **No keep-alive traffic** is sent.
15. **Capability status in the API, not the UI.** `scientific_status` and `operational_status` are stored on each engine in `earth_ai.py::ENGINES`, so the UI, reports and documentation cannot drift apart. The evidence strings were updated to the Phase 4.5 findings; the stale "1 chip" text was removed.
16. **Overview reads only the database.** The landing page no longer server-renders backend calls, so it renders while the Render API sleeps; live space weather loads client-side. This cut client JS on the landing page by 53 %.
17. **Accessibility over palette fidelity.** Three specified colour values fell below WCAG AA on the surfaces where they are used, and were adjusted (faint text; alert in dark; accent and warn in light). A separate `accent-strong` is used for filled buttons. The axe gate now fails CI on any violation.
18. **Defect found by the redesign.** The Infrastructure overview map had always failed: it asked for 1,600 deg², the limit was 400 deg². The limit was raised to 3,600 deg² in both the API and SQL (migration 0009). The upgrade file was renamed `supabase_upgrade_to_v0_4_6.sql` and verified from v0.3.0, v0.4.0 and v0.4.5-core.
19. **Results template without invention.** "Infrastructure implications" reports only proximity to registered assets, labelled as exposure context. "Suggested next steps" is fixed guidance per analysis type, labelled as not derived from the result. No risk score is computed.
20. **UI fixture is synthetic and labelled.** To exercise the results page and the report without live providers, the e2e Supabase double holds one completed analysis. Its title, data class (`simulated`) and notes say "UI test fixture". It exists only in the test double, never in a database seed.
21. **Historical screenshots preserved.** Phase 1–4 browser scripts now write to an ignored folder. Each phase's documentation keeps its own screenshots, and the 4.6 after-screenshots live in `docs/phase4_6/screenshots/after`.
22. **Production is verified by the owner, not by us.** The build environment cannot sign in to production (no credentials are requested, and the API is not reachable). `tests/e2e/prod_smoke.mjs` is read-only, runs once and takes credentials from the environment only.

## 2026-12-03 — v0.4.7

23. **Basemap clarity.** Two causes of the blurry globe were fixed:
    * the bundled Natural Earth II image has little detail when zoomed, so it was replaced with EOX WMTS tiles (Sentinel-2 cloudless 2024 at 10 m with an OSM labels overlay, OSM streets, terrain, Black Marble);
    * Cesium was rendering at CSS-pixel resolution, so it now uses device-pixel resolution with FXAA and screen-space error 1.5.

    EOX was chosen because it needs no API key and has a published licence. CARTO basemaps now require an API key. Cesium ion and Bing need a token. The licence is non-commercial, so it matches the current hosting; a commercial switch is listed in the hosting analysis. The fallback to the offline basemap triggers only when **no** tile has loaded, so transient failures do not degrade the map. The build environment cannot reach the tile host, so only the fallback path was exercised here; the owner verifies the high-resolution tiles in a browser.

## 2026-12-04 — first live `phase45` run (v0.4.8)

24. **Results are reported as they came out, failures included.**
    * Weather: 4 of 8 stations; network timeouts. Retries added; no station substituted.
    * RTC flood stage: 0 of 446 chips, caused by our date-parsing bug. Fixed; no estimate filled in.
    * Wildfire: HTTP 403. Signing fixed.
25. **No weather post-processing is deployed, although wind MOS passed the pre-registered rule.** The rule compares only with raw NWP and persistence. Station climatology was equally good, and MOS was clearly worse on strong winds, which are what ATM-001 is for. We record this as a decision taken *beyond* the rule, and we have not changed the rule after the fact.
26. **The raw-GFS humidity error looks too large to accept without a check.** A timing-alignment diagnostic (lagged correlation, −6 to +6 h) was added for the next run before the error is treated as physical.
27. **The heatwave headline uses the engine's own data requirement** (≥ 20 normal years) and ≥ 80 % season coverage. The unfiltered numbers are reported next to it. The filter was defined after the run, from the engine's documented rule, not from the results.
