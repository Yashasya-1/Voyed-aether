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
