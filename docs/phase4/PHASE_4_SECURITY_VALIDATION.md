# Phase 4 — Security Validation

| Control | Implementation | Evidence |
|---|---|---|
| Organisation isolation of hazards, geometries, forecasts, uncertainty, predictions, exposure | RLS select = organisation member; no insert/update/delete for users (engines write with the service role after the job row was created under the caller's RLS) | RLS R16–R18, R24, R26, R28; API tests (other org: 404 on event, export, asset hazards; list contains only own org) |
| Cross-organisation integrity | triggers: geometry ↔ event org, exposure ↔ asset org, forecast ↔ asset org, uncertainty ↔ forecast org | R01, R06 |
| Saved configurations | members read; analysts/admins insert as themselves; organisation column not updatable; viewers cannot write | R21–R23, R25, R27; API tests |
| Model catalogue | read-only for users; status cannot be promoted by users; validated status needs metrics + scope | R12–R15, R09 |
| Unsafe model artefacts | DB format CHECK (json/skops); SHA-256 verification; pickle refused; skops allow-list | R08; engine tests |
| Authentication | every `/v1/earth-ai` route requires a JWT (401 otherwise); web bridge allow-list for exact paths/methods | API test; e2e (unauthenticated bridge → 401) |
| Authorisation | org_admin/analyst to submit or save; viewer 403; other organisation 403; asset ownership checked (404) | API tests; e2e P4 checks |
| Input bounds | pydantic validators (area, dates, windows, grid cells, name pattern, configuration size); ID regexes before queries | API tests (6 invalid requests → 422) |
| Cancellation | RPC under the caller's RLS before the in-process task is cancelled; other organisation → 404 | API test |
| Secrets | SAS tokens appended only when opening a file, never stored in provenance; service key server-only | code review; secret scan |
| Audit | `hazard_events`, `analysis_configurations` changes → `audit_logs` | R10 |
| Anonymous access | anon has no grants | R29 |

Results: RLS Phase 4 **29/29**; API Phase 4 **15/15** (real PostgreSQL + PostGIS behind a PostgREST-compatible shim); e2e P4 checks pass; Demo J PASS. Not exercised: hosted Supabase PostgREST/GoTrue (apply the upgrade and run the post-deployment checks in the deployment guide).
