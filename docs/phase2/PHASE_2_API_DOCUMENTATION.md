# Phase 2 — API Documentation

Machine-readable spec: `packages/shared-types/openapi.json` (API version **0.2.0**, 37 paths, regenerated with `make openapi`). Interactive docs at `/docs` when the API runs with `ENVIRONMENT=development`.

## Conventions

- **Auth:** every `/v1/*` route except `/health` requires `Authorization: Bearer <Supabase access token>` (JWKS/ES256 or HS256 legacy secret). The browser never calls the API directly — the Next.js route `/api/aether/[...path]` forwards the user's session token through an allow-list of method + path patterns.
- **Rate limit:** 120 requests/minute per user (sliding window) → `429` with `Retry-After`.
- **Errors:** `{ "detail": { "code": ..., "message": ... } }`. Codes: `upstream_unavailable` (503), `credentials_missing` (503, with `names`), `validation_failed` (502), `rate_limited` (429/503), bound violations (422 with field list), `forbidden` (403).
- **Envelope for scientific data:** `{ source, provenance{provider, dataset, underlying_system, url, retrieved_at, from_cache, licence, attribution}, freshness{status, latest_time, age_hours}, kind, index_status?, units{}, series|points[], warnings[], rejected_records, missing_variables[] }`.
- Times ISO-8601 UTC; units canonical (see ingestion doc).

## Endpoints

### Space weather & solar (all roles)
| Method & path | Parameters / bounds | Returns |
|---|---|---|
| GET `/v1/space-weather/solar-wind` | `hours` 1–168 (RTSW file holds ~7 days) | speed, density, temperature, dynamic pressure (L1 1-min) |
| GET `/v1/space-weather/imf` | `hours` 1–168 | Bt, Bz GSM |
| GET `/v1/space-weather/xray` | `days` 1–7 | both GOES channels + R-level of latest |
| GET `/v1/space-weather/protons` | — | ≥10 MeV flux + S-level |
| GET `/v1/space-weather/kp-forecast` | — | 3-day Kp with observed/estimated/predicted labels |
| GET `/v1/space-weather/flares` · `/alerts` · `/scales` | `limit` ≤ 100 for alerts | NOAA products as issued |
| GET `/v1/space-weather/history/kp` | `start`, `end` (≤ 366 days), `definitive_only` | GFZ Kp with index status |
| GET `/v1/space-weather/dst` | `year` ≥ 1957, `month` | Kyoto Dst, status final/provisional/real-time |
| GET `/v1/space-weather/assessment` | — | SW-001 on current data, `inputs_missing`, errors per input |
| GET `/v1/solar/channels` · `/v1/solar/latest/{ch}/meta` · `/v1/solar/latest/{ch}.jpg` | `size` ∈ {256, 512, 1024} | SDO browse images + physics metadata |
| GET `/v1/space-weather/kp` (Phase 1) | — | SWPC Kp via legacy client |

### Earth
| Method & path | Bounds | Returns |
|---|---|---|
| GET `/v1/atmosphere/point` | lat/lon valid; `provider` open-meteo\|nasa-power; past ≤ 7 d, forecast ≤ 16 d; POWER range ≤ 10 years, ≤ 4,000 points returned | hourly/daily series with kind per value |
| GET `/v1/atmosphere/grid` | bbox ≤ 2,500 deg², `n` 2–10 (≤ 100 points) | current model values for the globe layer |
| GET `/v1/eo/fires` | bbox ≤ 400 deg², `days` 1–5 (API) / 1–10 (adapter), ≤ 5,000 points returned | FIRMS points (503 `credentials_missing` without key) |
| GET `/v1/eo/sentinel2/search` | bbox ≤ 4 deg², range ≤ 120 days | STAC items, cloud cover, processing baseline |
| GET `/v1/geocode` | `q` 2–60 chars | Open-Meteo/GeoNames place matches |

### Orbital
| GET `/v1/orbital/catalogue/search` | `q` 1–40 chars, NORAD ID or name (validated) | ≤ 25 objects with parameters |
| GET `/v1/orbital/objects/{norad_id}` | `minutes` 10–360, `step_s` 10–600 | elements, parameters, propagated track |
| GET `/v1/orbital/positions` · `/tracks` (Phase 1) | group allow-list, limits | positions/tracks |

### Analyses workspace
| Method & path | Notes |
|---|---|
| POST `/v1/analyses` → 202 | `type` = `atmospheric_point` (≤ 367 days; reference 10–45 years), `space_weather_history` (≤ 31 days), `sentinel2_indices` (AOI ≤ 0.04 deg², range ≤ 120 days). Viewer role → 403. Max 2 active jobs/user, 2 concurrent per process, 180 s timeout. Needs `SUPABASE_SERVICE_ROLE_KEY` on the API (503 otherwise). |
| GET `/v1/analyses?limit&offset&saved` | Pagination (limit ≤ 100); RLS-scoped. |
| GET `/v1/analyses/{id}` | 404 if not visible to the caller (no existence leak). |
| PATCH `/v1/analyses/{id}` | `{title?, saved?}` only. |
| GET `/v1/analyses/{id}/download?format=csv\|json` | Results with provenance header rows. |
| GET `/v1/analyses/{id}/files/{name}` | GeoTIFF/PNG/meta for Sentinel-2 jobs; name regex + path containment checks. |

### Data sources (monitoring)
| GET `/v1/sources` | Status per source from this process's log: operational / degraded / failing / unverified / credentials_missing; last success, recent failures, latency, bytes. |
| POST `/v1/sources/{id}/refresh` | Super admin; 60 s cooldown; returns probe result. |
| GET `/v1/sources/limits` | Effective request/job/cache limits. |
