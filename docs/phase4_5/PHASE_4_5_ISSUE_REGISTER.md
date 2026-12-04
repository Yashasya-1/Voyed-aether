# Phase 4.5 — Issue Register

Severity: **Critical** blocks a correct result or secure operation · **Major** wrong or misleading behaviour · **Minor** quality.

| ID | Issue | Severity | Status | Resolution / evidence |
|---|---|---|---|---|
| I-01 | API flood default (split-based Otsu) over-maps water 2.6×; test IoU 0.30 | Major (scientific) | **Open, disclosed** | Shown in the capability matrix and on every flood result. A replacement requires the pre-registered criteria C1–C8, and the RTC-domain experiment has not yet run. |
| I-02 | Learned flood models trained on GRD σ° dB; API supplies RTC γ° linear | Critical (would give silently wrong maps) | **Mitigated** | `input_schema` + `check_compatibility` refuse the model; the reason is reported in `model_info.not_applied_reasons` (tests `test_phase45_models.py`). |
| I-03 | Decimated large-area reads change texture statistics | Major | Mitigated | `max_pixel_spacing_m` = 12 m in the schema |
| I-04 | Running jobs lost on API restart; duplicates possible | Major | **Fixed** | Durable queue with leases, heartbeats, recovery and `dedupe_key` (RLS J01–J16; API `test_phase45_jobs.py`) |
| I-05 | Policy 0100 grants all functions to `authenticated`, re-opening worker functions | Critical (security) | **Fixed** | 0140 revokes; test J03 |
| I-06 | Weather "unseen stations" comparison always empty | Major (would hide results) | **Fixed** | `not_applicable` reporting + regression test |
| I-07 | ISD-Lite moved / ended | Critical for ATM validation | Fixed in code; **re-run pending** | NODD S3 mirror, period capped at 2025-08-23 |
| I-08 | Infrastructure overview map always failed (bbox 40°×40° > 400 deg² limit) | Major (UI) | **Fixed in v0.4.6** | Limit 3600 deg² in API and migration 0009; tests Q15, J24 |
| I-09 | Model artefacts not found when engines are installed as a package | Major | Fixed | `package-data`, `resolve_artefact_path` |
| I-10 | Production environment links (CORS, SITE_URL, Supabase redirects) not set | Critical (production) | **Open — owner action** | `PHASE_4_5_PRODUCTION_CONFIGURATION.md` |
| I-11 | Production database not upgraded to Phase 4.5/4.6 schema | Critical (production) | **Open — owner action** | Run `database/supabase_upgrade_to_v0_4_6.sql`. The API falls back to legacy jobs until this is done (`jobs.mode`). |
| I-12 | Render free instance sleeps (≈1 min cold start); queued jobs wait | Major (operations) | Mitigated in UI | Cold-start state with bounded automatic retry; no keep-alive traffic by design |
| I-13 | Vercel Hobby and Open-Meteo free API are non-commercial | Critical for commercial use | Open — business decision | `PHASE_4_5_COMMERCIAL_HOSTING_ANALYSIS.md` |
| I-14 | Engine evidence strings in the API were stale (e.g. "1 chip") | Minor | Fixed | `scientific_status` / `operational_status` / evidence updated |
| I-15 | FLD-001 v2 RTC stage retrieved 0 chips: metadata dates `2018/02/15` were not parsed | Critical for C2 | **Fixed, re-run needed** | `fld001_v2.py` |
| I-16 | FIR-001 validation: HTTP 403 reading MODIS assets with the collection token | Critical for Demo I | **Fixed, re-run needed** | Per-blob signing (`pc_signed`) |
| I-17 | ATM-001: 4 of 8 stations lost to TLS handshake timeouts | Major | Fixed | 3 attempts with back-off |
| I-18 | Raw GFS error at Indian stations exceeds persistence (T, RH) | Major (scientific) | **Open, disclosed** | Result limitations state the measured error; a timing-alignment diagnostic was added to rule out an artefact |
| I-19 | HTW summary included stations below the engine's 20-year normals rule | Minor | Fixed | Quality-filtered headline (`--resummarise`) |
