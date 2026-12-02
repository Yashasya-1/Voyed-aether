# Phase 2 — Data Ingestion Architecture

## 1. Layers

```
Provider HTTP APIs ──► HttpClient (engines/aether_ingest/net.py)
                         • timeout, bounded retries with exponential backoff, Retry-After honoured
                         • per-host minimum interval (CelesTrak 2 s, FIRMS 1 s, POWER 1 s)
                         • TTL LRU cache bounded by entries (256) and bytes (64 MB default)
                         • serve-stale-on-failure (flagged in warnings), credential redaction
                         • IngestionRecord log (deque) + sink → public.ingestion_runs
                     ──► Adapter (engines/aether_ingest/adapters/*)
                         • SourceInfo: licence, commercial use, attribution, domains, credentials
                         • parse → validate → convert to canonical units → Observation
                         • rejected records counted, never silently dropped
                     ──► DataBundle (standard representation, model.py)
                         • observations[], provenance, warnings, missing_variables,
                           rejected_records, freshness()
                     ──► Engines (aether_engines.*) and API (services/api/app/routers/science_v2.py)
```

## 2. Standard representation (`aether_ingest/model.py`)

`Observation` fields: `variable`, `value` (canonical unit; NaN→None), `unit` (must match `VARIABLES[variable]`, otherwise construction fails), `time` (must be timezone-aware UTC), `location` (GeoPoint / None for global indices), `kind` (ObservationKind), `index_status`, `quality_flags`, `source_id`.

`Provenance`: `source_id`, `provider`, `dataset`, `underlying_system`, `url` (credentials redacted), `retrieved_at`, `from_cache`, `licence`, `attribution`, `adapter_version`.

Canonical units (excerpt): °C, hPa, m/s, mm, %, W/m², km/s, cm⁻³, nT, W/m² (X-ray), pfu, dimensionless indices. `units.convert()` covers K→°C, kPa→hPa, km/h→m/s, kWh/m²/day and MJ/m²/day→W/m². Units are requested explicitly from upstream where possible (e.g. Open-Meteo `wind_speed_unit=ms`) and asserted on parse.

## 3. Reliability controls

| Control | Value | Where |
|---|---|---|
| Request timeout | 20 s API default (60 s in demo runner) | `HttpConfig.timeout_s` |
| Retries | 3, backoff 0.75 s × 2ⁿ, retry on 429/5xx/network only | `HttpClient.request` |
| Rate limiting (outbound) | per-host min interval; 429 → `RateLimited` with Retry-After | `net.py` |
| Rate limiting (inbound) | 120 req/min per user/IP, sliding window | `services/api/app/ratelimit.py` |
| Cache TTL | SWPC 2–30 min, GFZ 6 h, Kyoto 1 h, Open-Meteo 30 min (ERA5 24 h), POWER 24 h, STAC 1 h, SDO 10 min, CelesTrak ≥2 h | adapters |
| Freshness thresholds | L1 wind/IMF & X-ray 0.5 h, protons 1 h, SWPC Kp 6 h, FIRMS 24 h | `DataBundle.stale_after_hours` |
| Manual refresh | super admin only, 60 s cooldown per source, credentials checked first | `POST /v1/sources/{id}/refresh` |

## 4. Failure semantics (never substitute)

| Situation | Behaviour |
|---|---|
| Upstream down, nothing cached | `503 {code:"upstream_unavailable"}` — UI shows the error; no fixture, no default value |
| Upstream down, cached copy exists | served with `from_cache=true` and an explicit warning naming the failure and the retrieval time |
| Missing credentials (FIRMS) | `503 {code:"credentials_missing", names:["FIRMS_MAP_KEY"]}` |
| Malformed payload | `502 {code:"validation_failed"}`; rows that fail validation are counted in `rejected_records` |
| Bad request bounds | `422` with field errors |

## 5. Provenance persistence

When `SUPABASE_SERVICE_ROLE_KEY` is configured the API's `ingest._persist` sink writes each non-cached request to `public.ingestion_runs` (source, url redacted, status, HTTP status, latency, bytes, error). Analysis jobs store the full provenance list in `analysis_results`. Source status (`GET /v1/sources`) is computed only from the log — a source never contacted by the running process is `unverified`, never assumed `operational`.

## 6. Honest limits

- Status and cache are per API process; a restart (or the free-tier host sleeping) resets them. `ingestion_runs` keeps the durable history.
- There is no always-on scheduler on the zero-budget host. Data is fetched on demand when a user opens a panel or submits a job; this is stated in the UI ("on-demand retrieval"). Continuous monitoring is **not** claimed.
- The Phase 1 `/v1/space-weather/kp` and `/v1/orbital/*` routes still use the legacy `upstream.py` client (working, tested). Migration to the adapter layer is scheduled for Phase 3.
