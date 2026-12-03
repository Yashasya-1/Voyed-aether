# Phase 4 — Deployment Guide

Nothing was deployed by the build session.

## 1. Database (existing Supabase project)

> **Superseded (v0.4.6):** use `database/supabase_upgrade_to_v0_4_6.sql` — see `docs/phase4_5/PHASE_4_5_DEPLOYMENT_GUIDE.md`.

Supabase → SQL Editor → New query → paste all of **`database/supabase_upgrade_to_phase4.sql`** → Run. It contains the Phase 2, 3 and 4 upgrades and is idempotent (verified from v0.3.0 and from the Phase 1 schema). Check:

```sql
select count(*) from public.scientific_models where phase = 4;      -- 21
select status, count(*) from public.model_versions group by status;
```

## 2. API (Render)

`pip install -r services/api/requirements.txt` now includes `skops` (safe model artefacts). No new environment variables are required. `SUPABASE_SERVICE_ROLE_KEY` must be set (engines write results). `FIRMS_MAP_KEY` remains optional (wildfire detections). Memory: keep `MAX_CONCURRENT_JOBS=1` on 512 MB instances.

Network egress the API needs (in addition to Phase 2/3 hosts): `planetarycomputer.microsoft.com`, `*.blob.core.windows.net` (Sentinel-1 RTC, JRC, DEM), `flood-api.open-meteo.com`, `www.ncei.noaa.gov` (IBTrACS), `noaa-isd-pds.s3.amazonaws.com` (ISD-Lite station observations for ATM-001 experiments).

## 3. Web (Vercel)

Redeploy; no new variables. New pages: `/earth/earth-ai`, `/earth/flood-intelligence`, `/earth/extreme-weather`, `/earth/heatwave-intelligence`, `/earth/cyclone-intelligence`, `/earth/drought-intelligence`, `/earth/change-detection`, `/earth/forecast-workspace`, `/earth/historical-events`, `/research/model-registry`, `/research/model-performance`; `/earth/wildfire-intelligence` gains the analysis workspace.

## 4. Real-data experiments and validation

GitHub → Actions → **Scientific demonstrations (live data)** → Run workflow. It now also runs the Phase 4 demonstrations, the Sen1Floods11 event-holdout experiment and the ATM-001 post-processing experiment (timeout 5 h). Download the artifact, copy `experiments/runs/*` into the repository, then:

```bash
python scripts/build_phase4_catalogue.py   # registry.json + database seed from the new runs
python scripts/build_phase4_cards.py       # model/dataset cards and figures
./scripts/build-supabase-upgrade.sh        # refresh the single upgrade file
```

Re-run the upgrade SQL in Supabase to publish the new evaluations.

## 5. Post-deployment checks

1. `/research/model-registry` lists 21 models; `fld001-sar-splitbased-otsu-vh` shows Sen1Floods11 evaluations.
2. As an analyst, run a flood detection on a small AOI (e.g. Assam `91.0,26.0,91.1,26.1`, a recent date). The job completes with a result or fails with an explicit upstream reason.
3. As a user of another organisation, open the hazard-event export URL from step 2 → 404.
4. Save and delete an analysis configuration; a viewer cannot save one.
5. Schedule `select public.apply_retention();` (pg_cron) — it now covers Phase 4 tables.
