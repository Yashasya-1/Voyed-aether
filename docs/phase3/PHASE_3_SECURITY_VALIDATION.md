# Phase 3 — Security Validation

All database-level results below come from the **real migrations and policies** on PostgreSQL 16 + PostGIS 3. API results run against the same database through the PostgREST-compatible shim (`tests/pgrest_shim`), which executes each request as `authenticated`, with the caller's JWT subject, or as `service_role`, exactly as Supabase does.

## 1. Organisation isolation (Demonstration G)

| Attempt by organisation B on organisation A's private asset | Result | Evidence |
|---|---|---|
| Retrieve the asset | 404 | API test, e2e, Demo G |
| List / map / search | absent | API test, e2e, Demo G |
| Modify fields, parameters, thresholds | 404 | API test, Demo G, RLS Q04 |
| Archive | 404 | API test, Demo G |
| Run an exposure analysis or monitoring | 404 | API test, e2e, Demo G |
| Export / history / compare | 404 | API test, e2e, Demo G |
| Register into organisation A (API or `register_asset` RPC) | 403 | API test, e2e, Demo G, RLS Q03, Q29 |
| See or acknowledge A's alerts | empty / 404 | API test, e2e, RLS Q23 |
| See A's exposure records, thresholds, audit, monitoring, parameters | 0 rows | RLS Q25 |
| Move A's asset to B (`organisation_id` update) | permission denied (column grant) | RLS Q05 |
| Attach a parameter or group membership across organisations | constraint / RLS error | RLS Q06, Q24 |

Super admins see both organisations (RLS Q26; API test).

## 2. Role boundaries

| Role | Can | Cannot |
|---|---|---|
| Viewer | read assets, exposure, audit, alerts | register, edit, import, add thresholds, run monitoring, acknowledge (API 403; RLS Q18; e2e) |
| Analyst | register, edit, import, run analyses and monitoring | acknowledge alerts (no `alerts.manage`; RLS Q19; API 404) |
| Org admin | everything in their organisation, including acknowledgement | acknowledge in another user's name (Q20), edit alert text (Q22) |
| Any user | — | create alerts, exposure records or executions (Q10, Q11), or write monitoring bookkeeping (Q12) |

## 3. Insecure direct object references

- Every `{id}` endpoint loads the object with the caller's token first. "Not visible" and "not existing" return the same 404, so no existence leak is possible.
- IDs are validated as UUIDs before any database call.

## 4. Input and file handling

| Threat | Control | Test |
|---|---|---|
| XML external entities / entity expansion in KML | `defusedxml` | `test_kml_rejects_entity_expansion` |
| SQL injection via GeoPackage layer names | identifier quoted and escaped; values bound | `test_gpkg_hostile_table_name_is_escaped` |
| Zip bomb (KMZ) | 20 MB uncompressed limit | — |
| Oversized uploads | 5 MB at the bridge and the API; ≤ 1,000 features; ≤ 20,000 vertices | `test_import_limits` |
| Invalid or hostile geometry | GEOS validity, coordinate ranges, antimeridian refusal | GEO-001 validation tests |
| Unbounded queries | bbox ≤ 400 deg², limits on lists, windows, sampling, raster pixels | API and RLS tests |
| Scheduler abuse | constant-time secret comparison; endpoint not proxied | API test, e2e |
| Secrets in the repository | `.env` files ignored; secret scan in CI; no keys in the upgrade SQL | secret scan (test results) |

## 5. Audit

The database triggers (`SECURITY DEFINER`, fixed `search_path`) record:

- inserts, updates (field-level diff) and deletes on assets, parameters, thresholds, monitoring configurations, spacecraft profiles and vulnerability records;
- the acting `auth.uid()`.

Users cannot write the audit log (RLS read-only). Tested in RLS Q13 and the API history test.

## 6. Not covered

- The real Supabase Auth and PostgREST were not exercised. The shim reproduces their contract (role switching, JWT claim, bound parameters), but differences in PostgREST features (for example `Prefer` variants) could surface on deployment. The deployment guide includes a post-deploy check list.
- No penetration test or third-party review has been done.
