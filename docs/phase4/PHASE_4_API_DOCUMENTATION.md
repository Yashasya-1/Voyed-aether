# Phase 4 — API Documentation (`/v1/earth-ai`, API 0.4.0)

All endpoints require a Supabase JWT. Organisation data are read with the caller's token (RLS). Errors use `{"detail": {"code", "message"}}`. OpenAPI: `packages/shared-types/openapi.json` (77 paths).

| Method | Path | Purpose |
|---|---|---|
| GET | `/engines` | engines, statuses, evidence, inputs, limits |
| GET | `/models` | model registry (database; code fallback if not migrated) |
| GET | `/models/{model_id}/evaluations` | versions and evaluations (404 if unknown) |
| GET | `/datasets` | datasets and versions |
| GET | `/experiments` | experiment runs |
| GET | `/case-studies` | historical case-study catalogue |
| POST | `/analyses` | submit an Earth AI job (202) |
| POST | `/analyses/{id}/cancel` | cancel (404 other org / unknown; 409 already finished) |
| GET | `/hazard-events` | organisation hazard results (filters: organisation, type) |
| GET | `/hazard-events/{id}` | event + geometries |
| GET | `/hazard-events/{id}/export?format=geojson|csv` | export |
| GET | `/assets/{id}/hazards?days=` | hazards near the asset, exposure predictions, forecast records |
| GET / POST | `/configurations` | saved analysis configurations |
| DELETE | `/configurations/{id}` | delete |

Job status, results and files use the existing `/v1/analyses/{id}`, `/download`, `/files/{name}`.

## `POST /analyses` body

```json
{"organisation_id": "uuid", "title": "optional", "request": {"type": "flood_detection", "bbox": [91.0, 26.0, 91.1, 26.1], "event_date": "2022-06-18"}}
```

| `type` | Required | Limits |
|---|---|---|
| `flood_detection` | bbox, event_date | ≤ 0.1 deg²; date 2014-10-01…today; post 1–12 d; pre 6–48 d; band VH/VV; method otsu/ki |
| `flood_susceptibility` | bbox | ≤ 0.05 deg² |
| `river_discharge` | latitude, longitude | forecast 1–30 d |
| `atmospheric_forecast` | asset_id **or** latitude/longitude | 1–7 days; model gfs/ecmwf/best_match; asset must belong to the organisation (404 otherwise) |
| `heatwave` | latitude, longitude | region plains/coastal/hills; 1–10 days |
| `wildfire` | bbox | ≤ 25 deg²; 1–10 days; radius ≤ 100 km |
| `drought` | latitude, longitude | scale 1–24 months |
| `cyclone` | — | subset NI/ACTIVE/last3years; ≤ 50 storms; name pattern-checked |
| `change_detection` | bbox, before/after windows | ≤ 0.04 deg²; windows ≤ 90 d; after after before |
| `data_fusion` | bbox, target_time | ≤ 0.05 deg²; ≤ 2 M grid cells; tolerance ≤ 480 h |

Authorisation: org_admin or analyst of the organisation (or super admin); viewers receive 403; per-user active-job limit (429); rate limit per user (Phase 1 middleware). Jobs run in the API process with the existing time limit and concurrency semaphore; results are persisted with the service role after the job row was created under RLS.

## Result envelope (all engines)

`status` (`ok` / `abstained` / `no_scene` / `no_data`), `engine` (id, version), method, times (observation / retrieval / issue basis), outputs, `uncertainty`, `limitations`, `provenance`, `exposure`, `explanation` (8 deterministic sections: what, model, observations, method, exposed assets, uncertainty, assumptions, cannot determine), files.
