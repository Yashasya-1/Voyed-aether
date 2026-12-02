# Test report — Phase 0/1 build session (2026-12-02)

> **Phase 2 update:** current results are in [phase2/PHASE_2_TEST_RESULTS.md](phase2/PHASE_2_TEST_RESULTS.md). This page records Phase 1.

Environment: Linux build container, Python 3.13, Node 22, PostgreSQL 16 + PostGIS 3, Next.js 16.4.6,
headless Google Chrome. Outbound access to NOAA SWPC, CelesTrak and Supabase was **blocked** in this
environment, which made the "data failure" paths testable for real but meant no live scientific data
and no real Supabase project were exercised.

## Suites executed

| Suite | Command | Result |
|---|---|---|
| Python lint | `ruff check .` | ✅ clean |
| Engines (Kp/G-scale, SGP4) + worker | `pytest engines/tests services/scientific-engine/tests` | ✅ 31 passed |
| API (auth, roles, provenance, failures, CORS, secrets) | `cd services/api && pytest` | ✅ 33 passed |
| Database migrations + RLS (real PostgreSQL 16 + PostGIS) | `./scripts/test-db.sh` | ✅ 28/28 RLS assertions; idempotent re-apply OK |
| Web lint / typecheck / unit tests | `npm run lint && npm run typecheck && npm test` | ✅ clean / clean / 31 passed |
| Web production build | `npm run build` | ✅ succeeded (22 routes + proxy) |
| Client bundle secret scan (with canary secrets set at build) | `npm run check:secrets` | ✅ 0 hits in 29 files |
| Full-stack HTTP end-to-end (real Next server + real API + Supabase test double) | `python tests/e2e/run_e2e.py` | ✅ 39/39 (see `docs/e2e-output.txt`) |
| Headless browser UI check (real login form, globe, mobile) | `node tests/e2e/ui_check.mjs` | ✅ see below; screenshots in `docs/screenshots/` |

## Acceptance tests (specification §23)

| # | Acceptance test | Executed? | Result | Evidence |
|---|---|---|---|---|
| 1 | Unauthenticated users cannot access protected pages | Yes | ✅ Pass | e2e: 5 protected routes → 307 `/login`; API bridge → 401; unit: every nav route guarded |
| 2 | Authorised users can log in | Yes (against Supabase test double) | ✅ Pass | e2e via the real `signIn` server action; browser: form → `/dashboard` |
| 3 | Invalid credentials are handled correctly | Yes | ✅ Pass | e2e + browser: "Incorrect email address or password.", no cookies; unknown email gives the identical message |
| 4 | Logout invalidates the appropriate session | Yes | ✅ Pass | e2e: POST sign-out → 303, cookies cleared, auth server records revocation, dashboard then redirects; cross-origin sign-out → 403 |
| 5 | Organisation A cannot access Organisation B's data | Yes (real Postgres RLS) | ✅ Pass | RLS T01–T07, T10, T22–T24 |
| 6 | Role restrictions enforced on the server | Yes | ✅ Pass | RLS T08, T12–T17, T21, T28; API 403 tests; e2e server redirects to `/forbidden` for viewer/org-admin |
| 7 | Dashboard loads | Yes | ✅ Pass | e2e + browser screenshot `03-dashboard-desktop.png` |
| 8 | Navigation works | Yes | ✅ Pass | e2e: 7 module pages render; unknown module → 404; role-filtered sidebar |
| 9 | Interactive globe loads | Yes (headless Chrome, SwiftShader WebGL) | ✅ Pass | Cesium canvas 746×502, no fallback triggered |
| 10 | Frontend communicates with backend | Yes | ✅ Pass | e2e: `/api/aether/v1/system/status` → API 200 |
| 11 | Database migrations execute correctly | Yes (PostgreSQL 16 + PostGIS; Supabase emulation stub) | ✅ Pass | `test-db.sh`; **not yet run on a real Supabase project** |
| 12 | Missing API credentials produce understandable errors | Yes | ✅ Pass | API tests: missing `SUPABASE_URL` / `SUPABASE_SERVICE_ROLE_KEY` → 503 naming the variable. Web: the login page's missing-configuration message is implemented but not covered by an automated test |
| 13 | Scientific data failures do not generate fabricated measurements | Yes (real upstream failure) | ✅ Pass | API tests (503/network/invalid payload/stale-last-good); e2e + browser: SWPC and CelesTrak blocked → "Kp index unavailable … No values are shown", satellites "unavailable" |
| 14 | Secrets are not exposed to the browser | Yes | ✅ Pass | Bundle scan with canaries; e2e HTML scan; API diagnostics report presence only |
| 15 | The application is responsive | Yes (390×844 and 1440×900) | ✅ Pass | No horizontal overflow on mobile (after a fix made during the session); screenshots 03 and 06 |
| 16 | Production builds complete successfully | Yes | ✅ Pass | `next build` succeeded; Docker images **not built** (no Docker daemon available) |

## Not executed / limitations of the evidence
- **No real Supabase project** was used. Login/logout were tested against a test double implementing the
  GoTrue/PostgREST endpoints the app calls. Password-recovery and invitation emails were not sent.
- **Live SWPC/CelesTrak data** never reached the API (egress blocked). Success paths are covered by unit
  tests with fixtures; the CelesTrak JSON response format is confirmed from documentation only.
- **Docker images** were not built (no daemon). The Dockerfiles have not been exercised.
- **CI workflow** (`.github/workflows/ci.yml`) was written but has not run on GitHub.
- **Deployment** to Vercel/Render was not performed.
- The globe was rendered with software WebGL (SwiftShader); real-GPU browsers and Safari were not tested.

## Defects found and fixed during testing
1. `sgp4.omm` rejected epochs without fractional seconds → engine now normalises the epoch (regression test added).
2. Sign-out was redirected by the route guard when no session existed, and its Origin check compared
   against Next's internal host → now public and compared with the request's `Host`.
3. Mobile layout clipped the globe and panels (grid min-width) → fixed; legend moved clear of Cesium's controls.
4. Missing favicon (404) → added.
