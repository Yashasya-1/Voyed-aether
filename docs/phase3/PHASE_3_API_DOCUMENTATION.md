# Phase 3 — API Documentation (`/v1/infrastructure`, API 0.3.0)

The machine-readable spec is `packages/shared-types/openapi.json` (63 paths). The browser reaches these endpoints only through the Next.js bridge `/api/aether/…`. The bridge forwards an allow-list of methods and paths, handles multipart uploads up to 5 MB, and does not expose the scheduler endpoint.

## Security model

- **Authentication.** A Supabase JWT is required on every endpoint; otherwise 401.
- **Authorisation.** Every read and write uses the **caller's token**, so PostgreSQL RLS decides visibility. An asset from another organisation returns **404**, indistinguishable from a missing one, which prevents IDOR and existence leaks.
- **Writes.** Role checks happen in the API (org admin or analyst for writes; org admin for acknowledgement) *and again* in RLS.
- **Service role.** Used only to store engine outputs (exposure records, executions, exceedance events, alerts), and only *after* the caller's token has proven access to the asset. Scheduled monitoring uses the shared secret plus the service role.
- **Input validation.** Pydantic models with bounds; geometry validated by GEO-001; parameters by the classification schema; thresholds require a source.
- **Rate limit.** 120 requests per minute per user (inherited from Phase 2).

## Endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/categories` | 39 types, schemas, provenance vocabulary, threshold variables and units |
| GET | `/assets` | filters: domain, category, status (active/archived/all), q (name/identifier), group_id, priority; pagination `limit` ≤ 200, `offset` |
| GET | `/assets/map` | GeoJSON for a bbox ≤ 400 deg² (RPC `assets_in_bbox`), ≤ 2,000 features |
| POST | `/assets` | register (terrestrial: geometry or bbox; spacecraft: `spacecraft.norad_id` or `spacecraft.tle`); parameters ≤ 200, thresholds ≤ 50, optional monitoring; atomic (`register_asset`); returns `registration_report` (missing parameters, unavailable analyses); 409 on duplicate code or NORAD |
| GET | `/assets/{id}` | full digital representation |
| PATCH | `/assets/{id}` | general fields and geometry (kind validated against the type) |
| POST | `/assets/{id}/archive[?restore=true]` | archive or restore |
| PUT | `/assets/{id}/parameters` | upsert ≤ 200 validated parameters |
| DELETE | `/assets/{id}/parameters/{key}` | remove a parameter |
| GET | `/assets/{id}/history` | audit log (≤ 500) + monitoring executions |
| GET | `/assets/{id}/export?format=geojson\|json\|csv` | CSV = parameters with provenance |
| POST | `/import` | multipart: `file`, `organisation_id`, `default_category`, `dry_run` (default true); ≤ 5 MB, ≤ 1,000 features; per-row errors |
| GET / POST | `/groups` | list (with member counts) / create |
| POST | `/groups/{id}/members` | add 1–500 assets |
| DELETE | `/groups/{id}/members/{asset_id}` | remove |
| GET | `/spacecraft/lookup/{norad}` | live CelesTrak GP → orbit parameters and class; 404 when not catalogued |
| POST | `/assets/{id}/elements/refresh` | append the latest element set to the history |
| POST | `/assets/{id}/exposure` | body `mode`: `current_forecast` (past_days ≤ 7, forecast_days ≤ 7, model, include_fires, fire_radius_km ≤ 200) · `historical` (start_year ≥ 1981, ≤ 45 years) · `orbital` (start, hours ≤ 168, step_s ≥ 60, ≤ 2,000 samples, optional scenario drivers); `save` (default true) |
| GET | `/assets/{id}/exposure` | assessment history (≤ 100) |
| GET | `/exposure/{record_id}` | one stored assessment |
| GET / POST | `/assets/{id}/thresholds` | list / add (unit must match the variable; source required) |
| PATCH / DELETE | `/thresholds/{id}` | update / remove |
| PUT | `/assets/{id}/monitoring` | create or update the configuration (interval 60–10,080 min, cooldown, alert level, status active/paused) |
| POST | `/assets/{id}/monitoring/run` | manual execution (writer roles; needs the service key on the server) |
| GET | `/monitoring` | configurations, the 50 latest executions, scheduler status note |
| POST | `/monitoring/run-due` | **scheduler only**: header `X-Aether-Cron-Secret`, compared in constant time; not reachable through the web bridge |
| GET | `/alerts?open_only&asset_id&limit` | organisation alerts |
| POST | `/alerts/{id}/acknowledge` | org admin; records the acting user |
| POST | `/compare` | 2–6 assets of one domain; latest stored assessment each; no ranking or composite score |

## Error codes

| Code | HTTP | Meaning |
|---|---|---|
| `invalid_geometry` | 422 | bad coordinates, invalid polygon, wrong geometry kind |
| `invalid_parameters` | 422 | list of per-parameter errors |
| `invalid_request` | 422 | bound or validation failure; message lists the reason |
| `deprecated_category` | 422 | a superseded Phase 1 category code was used |
| `missing_geometry` / `missing_elements` | 422 | registration needs a location or orbital elements |
| `invalid_elements` | 422 | TLE format or checksum, OMM parse error |
| `duplicate` | 409 | asset code or NORAD already registered in the organisation |
| `not_in_catalogue` | 404 | NORAD ID has no current GP data |
| `not_found` | 404 | not visible under RLS |
| `forbidden` | 403 | role not permitted |
| `upstream_unavailable` / `credentials_missing` / `upstream_invalid` | 503 / 503 / 502 | provider down, key missing, invalid payload — no substitute data |
| `not_configured` | 503 | monitoring needs `SUPABASE_SERVICE_ROLE_KEY` |
| `unauthorised` | 401 | scheduler secret wrong or missing |
