# Phase 4.5 — Security Regression

| Layer | Suite | Result |
|---|---|---|
| RLS Phase 1 / 2 / 3 / 4 / 4.5 | `scripts/test-db.sh` | **28/28 · 15/15 · 29/29 · 29/29 · 24/24** |
| Upgrade path | `verify-upgrade.sh` from v0.3.0, v0.4.0, v0.4.5-core (applied twice) | all suites pass |
| API security regression | `services/api/tests/test_phase45_security.py` (36 cases: cross-organisation reads and writes on every new endpoint, role checks, bridge allow-list, error bodies without internals, bbox regression) | pass |
| Full API suite | `pytest` | **154 passed** |
| End-to-end | `scripts/e2e-local.sh` | **141/141** (auth, roles, isolation, secrets not in HTML, bridge refusals, legacy redirects) |

## Demonstration L — organisation isolation

Organisation B cannot see or cancel organisation A's jobs (J13). It cannot read A's alerts or assets (Phase 3 suite, e2e "other organisation cannot see the alert"). An unknown or foreign analysis id returns 404 on the results page, which leaks nothing about existence (e2e P4.6 check).

## Findings in this phase

1. **Fixed:** blanket `grant execute … to authenticated` in policy 0100 re-opened the worker-only functions. Now revoked explicitly (J03).
2. **Verified:** model activation requires super-admin **and** a passing promotion decision. It cannot be bypassed by direct table writes (J14–J17).
3. **New bridge rules** (`health`, `v1/earth-ai/deployments` GET only) are read-only. Activation and rollback are **not** bridged; they need a direct super-admin API call.
4. Display preferences are stored in `localStorage` only and never influence data access.

No CORS, auth or RLS rule was weakened.
