# Phase 4 — Initial Audit

Audit date: 2026-12-02. Checkpoint: git tag `v0.3.0` (Phase 3 commit). Phase 4 builds on it without rebuilding.

## State inherited from Phases 0–3

| Area | State at v0.3.0 | Verified for Phase 4 |
|---|---|---|
| Authentication, organisations, RLS | Supabase Auth; `private.is_org_member` / `has_org_permission`; RLS suites 28 + 15 + 29 assertions | Re-run: all pass; Phase 4 adds 29 more (all pass) |
| Infrastructure registry | 39 types, geometry, provenance-tracked parameters, thresholds, monitoring | Phase 4 exposure writes `infrastructure_exposure_predictions` against the same assets (asset-organisation trigger) |
| Exposure (EXP-E01/S01) | Implemented; **live validation pending** (Phase 3 verdict B) | Reused for forecast exposure; still not validated against live data |
| Scientific datasets | Open-Meteo, NASA POWER, FIRMS, Earth Search S2, CelesTrak, NOAA SWPC, GFZ, Kyoto | Phase 4 adds Planetary Computer (S1 RTC, JRC GSW, Cop-DEM, WorldCover), GloFAS (Open-Meteo), IBTrACS |
| Anomaly detection | ENV-001 (seasonal z-score, IMD flags), SW-001 | Reused ideas; Phase 4 adds abstention and calibration rules |
| Scientific validation | Phase 2 and 3 live demonstrations **blocked** (no network in the build environment) | Phase 4: one real Sentinel-1/Sentinel-2 chip with an independent label reachable via GitHub; everything else still blocked |
| Analysis jobs | In-process bounded executor (`jobs.py`), RPC `cancel_analysis_job` existed but no API route | Phase 4 adds Earth AI job types, a cancel route and in-process task cancellation |
| Phase 1 tables `scientific_models`, `model_versions`, `model_evaluations` | Present but unused | Extended in migration 0007 instead of duplicated |

## Technical debt and placeholders found

1. The navigation listed "Flood Intelligence", "Model Performance" and "Global Intelligence" as planned placeholders. Phase 4 implements the first two; "Global Intelligence" and "Land Surface Analysis" remain planned.
2. No machine-learning dependencies beyond scikit-learn; no safe model-artefact format. Phase 4 adds `skops` (allow-listed loading) and refuses pickle.
3. The retention constraint added in 0006 could not be re-applied once later migrations add tables. Fixed: the constraint is now `NOT VALID` in 0006 and fully redefined in 0007.
4. `apply_retention()` did not cover Phase 4 tables. Extended.
5. Supabase upgrade path was a Phase 3 file. Replaced by `supabase_upgrade_to_phase4.sql` (covers Phase 1 → 4; verified from v0.3.0 and from the Phase 1 commit).

## Computational resources

| Environment | Resources | Implication |
|---|---|---|
| Build workspace | 2 vCPU, 8 GB RAM, no GPU, outbound network limited to package registries and GitHub raw content | CPU-only methods; real data only where reachable through GitHub |
| User laptop (spec) | i5-1235U, 8 GB, integrated graphics | Same class; all engines bounded to < 0.5 GB per job |
| GitHub Actions runner | 4 vCPU, 16 GB, internet | Full Sen1Floods11 and ATM-001 experiments run here (workflow provided) |

## Data licensing review (summary — details in PHASE_4_DATASET_LICENSING.md)

Free-tier Open-Meteo APIs (forecast, previous runs, flood) are **non-commercial**. Copernicus Sentinel, JRC GSW, ESA WorldCover and Sen1Floods11 permit commercial use with attribution. NOAA IBTrACS and ISD are US public domain (ISD non-US stations carry WMO Resolution 40 conditions). GPM IMERG and SMAP require Earthdata Login and were not integrated.

## Starting assumption

Software tests passing in Phases 2–3 do **not** imply scientific validity; their engines are not treated as validated in Phase 4.
