# Engineering decision record

Each entry: context → decision → consequences.

### ADR-001 Next.js 16 `proxy.ts` instead of `middleware.ts`
Next.js 16 renamed the middleware convention to `proxy`. The installed version (16.4.6) documents
`middleware` as deprecated, so session refresh and route protection live in `apps/web/src/proxy.ts`.

### ADR-002 Supabase identity is verified with `getClaims()` on the server
`getSession()` reads unverified cookie contents. All server-side identity uses `getClaims()`, which
verifies the JWT against the project's JWKS (asymmetric keys) or with the Auth server (legacy). The
access token is only *forwarded*; the API verifies it again independently.

### ADR-003 The API forwards the user's token; RLS is the source of truth
Using the service-role key for reads would make every missing `where organisation_id = …` a data leak.
The API reads tenant data through PostgREST with the caller's token. The service-role key is used in
exactly one code path (invitations), after an explicit role check.

### ADR-004 Role model: platform super admin + per-organisation roles
`profiles.is_super_admin` is platform-level. `org_admin | analyst | viewer` are per-organisation roles
in `organisation_memberships`. Permissions are a table (`role_permissions`) read by
`private.has_org_permission()`, so the same rules drive RLS and documentation. A trigger blocks
self-promotion to super admin; another keeps at least one org admin per organisation.

### ADR-005 Analysis jobs cannot be updated by users
Allowing `UPDATE` on `analysis_jobs` would let a user mark a job completed with forged results. Users
may only insert queued jobs and cancel via `public.cancel_analysis_job()`; status transitions are made
by the worker (service role). Users cannot write observations, models or results at all.

### ADR-006 CesiumJS without Cesium ion
Cesium ion requires an account token and has usage limits. The globe uses the Natural Earth II imagery
bundled with CesiumJS and the WGS84 ellipsoid. It is clearly labelled as a static basemap, not live
imagery. Assets are copied by `postinstall` to `public/cesium`. Fallback: a table of the same data
when WebGL is unavailable.

### ADR-007 Hand-written shadcn-pattern components
The shadcn CLI fetches from its registry, which was not reachable from the build environment. The
components in `apps/web/src/components/ui` follow shadcn conventions (Radix primitives, `cva`,
`cn`), and `components.json` is present so `npx shadcn add …` works later.

### ADR-008 Python engines live in `engines/aether_engines/<name>` (underscores)
The specification shows `engines/space-weather` etc. Hyphenated directories are not importable Python
packages, so the engines are one installable package (`pip install -e engines`) with sub-packages
`space_weather`, `orbital_mechanics`, `atmospheric`, `earth_observation`, `infrastructure_risk`.

### ADR-009 Kp → G-scale uses the integer part of Kp
NOAA places Kp 9- in G4, implying classification by the integer Kp class. We floor Kp, so 5- (4.67) is
below G1. The convention is stated in every response's `methodology`.

### ADR-010 Orbital output is `derived`, never `observed`
SGP4 positions are propagated estimates. Element-set epochs and ages are shown; sets older than seven
days raise a warning. Curated CelesTrak groups only (max 40 objects/request, cached 2 h) to respect
CelesTrak's usage policy and free-tier CPU.

### ADR-011 Heavy scientific libraries deferred
xarray, rasterio, geopandas, scikit-learn and PyTorch are not installed in Phase 1 because no Phase 1
engine uses them; adding them would bloat the free-tier image without benefit. They arrive with the
Phase 4 engines.

### ADR-012 Database migrations as plain SQL + `psql`
Plain, ordered, idempotent SQL works with the Supabase SQL editor, `psql`, CI service containers and
the local test harness alike. Policies are kept in a separate folder and applied after migrations.

### ADR-013 Remember-me via session cookies
When unchecked, Supabase auth cookies are written without `Max-Age`/`Expires`, so the browser drops
them on exit. The refresh token remains revocable server-side.

### ADR-014 Sign-out scope
Sign-out revokes the current device's session (`scope: "local"`). Completing a password reset revokes
all sessions (`scope: "global"`).

### ADR-015 Infrastructure writes go through the API
Assets are registered through `register_asset()`, called with the user's token, so RLS still decides what is allowed, and the asset, parameters, thresholds and element set are created in one transaction. Computed records (exposure, monitoring executions, alerts) are written with the service role, but only after the user's token has proven read access to the asset. A 404 does not reveal whether an asset exists in another organisation.

### ADR-016 PostgREST-compatible shim for tests
The build environment cannot reach hosted Supabase. `tests/pgrest_shim` serves the subset of PostgREST that the API uses. It runs each request as `authenticated` with `request.jwt.claims`, or as `service_role`, against a real PostgreSQL + PostGIS cluster, so the real policies are tested. The shim is test-only and never deployed.

### ADR-017 No background scheduler on free hosting
Monitoring runs on demand. `POST /monitoring/run-due` (shared secret, batch-bounded) lets an external scheduler such as GitHub Actions cron or pg_cron + pg_net evaluate due assets. The UI does not claim continuous monitoring.

### ADR-018 Exposure-only vulnerability by default
No fragility curves, failure probabilities or risk scores are produced. A lognormal fragility evaluation runs only for a curve the organisation marked validated and cited. Otherwise the output is exposure with the consequence questions an engineer should ask.

### ADR-019 Scope subset for geospatial sources
DEM elevation (Copernicus GLO-90 via Open-Meteo) is integrated. Land cover, surface water and coastlines are deferred to Phase 4. The readers and zonal statistics exist, but the data paths and licence checks are not done. Distances to water or coast are user parameters labelled with their provenance.

### ADR-020 Compact stored exposure records
Monitoring records drop hourly series and per-point data (≈ 14.5 KB) to fit Supabase Free. User-initiated records keep the worst-case series for charts. The default retention is 60 days.

### ADR-021 No pickle: JSON and skops model artefacts
Model artefacts are loaded only if registered with a SHA-256 and stored as JSON (linear models, own inference code) or skops with an allow-list of scikit-learn types. The database rejects other formats.

### ADR-022 Group/temporal splits only
Training, validation and test data are split by whole events, stations or time with an embargo; within-scene pixel splits are used only for demonstrations and labelled not independent. Model selection never touches the test split.

### ADR-023 Evidence-based model statuses
A model's status comes from evidence: one real chip leaves a model `software_tested`; only an independent evaluation with a stated scope can make it `scientifically_evaluated`, and `validated_within_scope` is enforced by a database constraint.

### ADR-024 Consume NWP; do not train weather models
GraphCast/Pangu/FourCastNet/Aurora were not run (GPU, data volume, licences). Phase 4 post-processes established NWP and claims skill only at lead times supported by a validation bootstrap against raw NWP and persistence.

### ADR-025 No probabilities without calibration
Probabilities require a calibration record (n ≥ 200, ECE ≤ 0.05) evaluated on a later period. Ensemble member fractions are labelled "not a probability".

### ADR-026 Resolution-honest fusion
Coarse layers are replicated (nearest) with their native resolution kept as effective resolution; smoothing interpolation is refused unless explicitly requested.

### ADR-027 Earth AI jobs reuse the in-process executor
Phase 4 jobs use the Phase 2 bounded executor (time limit, semaphore, per-user limit) plus cancellation; a separate worker is planned for Phase 5.

