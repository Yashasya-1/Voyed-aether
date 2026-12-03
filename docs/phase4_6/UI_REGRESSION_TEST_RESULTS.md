# Phase 4.6 — UI Regression Test Results

| Suite | Result |
|---|---|
| TypeScript (`tsc --noEmit`) | pass |
| ESLint incl. React Compiler rules (`eslint src`) | 0 problems; 10 compiler findings fixed during the redesign (state set in effects, impure calls during render, reassignment after render) |
| Unit (`vitest`) | **57 passed**: navigation IA (9 workspaces, unique hrefs, engine IDs only as keywords, role visibility, path resolution, redirects resolve), failure-kind mapping, job display states, plus the earlier suites |
| Production build | pass |
| End-to-end (`scripts/e2e-local.sh`) | **144/144**: all earlier checks with updated markers, plus 26 Phase 4.6 checks (13 new workspaces, 6 legacy redirects, results page, report route, cross-organisation 404, unknown-id 404, nine workspaces in navigation, viewer blocked from the wizard) |
| Browser gate (`ui_phase46.mjs`) | 18 pages × 3 viewports: **0 axe violations, 0 overflow**; keyboard skip link and palette pass; light theme 0 violations; results page shows all six template sections and the report all six report sections; no page errors except the 503s the harness causes deliberately by blocking providers |
| Phase 1–4 browser scripts | pass (screenshots now written to an ignored folder, so the screenshots in each phase's docs remain a record of that phase) |

## Coverage of the requested areas

| Area | Covered by |
|---|---|
| Redesigned navigation | unit IA tests; e2e workspaces |
| Protected routes | e2e: unauthenticated redirects (`/overview`, `/analysis/new`, `/settings/team`, …) |
| Organisation permissions | e2e: viewer blocked from wizard, team, integrations; organisation B gets 404 on organisation A's result |
| Analysis workflows | e2e job lifecycle (Phase 2/4) + wizard page + results/report fixture |
| Map interactions | browser: Earth workspace renders; globe toolbar target sizes. Picking a point is **not** automated (WebGL click). |
| Responsive layouts | browser: 3 viewports |
| Error handling / loading | unit (failure kinds); browser runs with providers blocked show error states |
| Scientific data presentation | data-class badges on results/report; capability matrix |
| Accessibility | axe gate |
| Search | browser: palette opens, finds "Flood", closes on Escape |
| Existing API integration | all earlier e2e bridge checks |

## Blocked / not run

* Production UI (the owner runs `prod_smoke.mjs`).
* Human usability testing.

The results page and report were exercised with a **synthetic, clearly labelled fixture**, because the harness blocks live providers.
