# Phase 4.5 — Initial Audit

**Starting point.** v0.4.1 (commit `6364d82`, tag `v0.4.1-pre45` on `923eb12`), with Phases 0–4 implemented and the fix5 ISD-Lite correction applied. The rollback checkpoint for this phase is tag `v0.4.1-pre45`.

## State found

| Area | Finding | Consequence for Phase 4.5 |
|---|---|---|
| Production | The web app is live on Vercel (`voyed-aether.vercel.app`, Hobby plan) and the API on Render (`voyed-aether-api.onrender.com`, free instance, reported healthy at v0.4.1). CORS, `SITE_URL`, `PUBLIC_SITE_URL` and the Supabase redirect configuration had not been set. | Configuration guide and smoke test (`PRODUCTION_CONFIGURATION`, `tests/e2e/prod_smoke.mjs`) |
| Flood default | The API's split-based Otsu scored IoU 0.30 on the Sen1Floods11 event holdout and over-mapped water 2.6×. Logistic regression scored 0.57 but was trained on GEE GRD σ° (dB) while the API reads Planetary Computer RTC γ° (linear). | Preprocessing audit, compatibility gate, RTC-domain experiment, pre-registered promotion |
| Weather validation | Three live runs failed: NOAA moved ISD-Lite to the NODD bucket, and ISD ends on 24 Aug 2025. | The downloader was fixed in fix5; periods were capped; a re-run is required. |
| Heatwave / wildfire | Software tests only. | Validation scripts against IMD 2024 spells and MCD64A1 |
| Jobs | In-process `asyncio` tasks. A restart lost running jobs, and there was no de-duplication. | Durable PostgreSQL queue |
| Model management | Registry with evidence-based statuses. There was no notion of which model the API actually runs. | `model_deployments`, activation gate, rollback |
| Tests at start | engines 211, API 108, web unit 46, DB 28/15/29/29, e2e 118/118 | Baseline for regression |

## Preserved

All Phase 0–4 functionality is kept. Every behaviour change is listed in `PHASE_4_5_ENGINEERING_LOG.md` and in the CHANGELOG.
