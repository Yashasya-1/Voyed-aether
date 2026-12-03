# Phase 4.6 — Performance Comparison (v0.4.5-core → v0.4.6)

Both versions were built with `next build` (Turbopack), with identical dependencies, in the same environment. Client JavaScript is the sum of the chunks referenced by each route's client manifest plus the root main files, gzip level 6. CesiumJS is loaded lazily in both versions and excluded. Raw data: `data/js_bundle_comparison.json`.

| Route | Before (gzip) | After (gzip) | Δ |
|---|---|---|---|
| Landing after sign-in (`/dashboard` → `/overview`) | 366 KB | **173 KB** | **−193 KB (−53 %)** |
| Login | 150 KB | 150 KB | 0 |
| Flood workspace | 167 KB | 178 KB | +11 KB |
| Infrastructure | 165 KB | 176 KB | +11 KB |
| Advanced analysis (was Scientific workspace) | 361 KB | 371 KB | +10 KB |
| Earth map workspace (new) | — | 175 KB | — |
| New analysis wizard (new) | — | 177 KB | — |

* **Why the landing page is lighter:** the old Mission Control server-rendered the Kp chart (ECharts), the X-ray panel and four tables. Overview renders figures from the database and loads space weather as a small client card.
* **Why other pages are about 11 KB heavier:** the app shell now includes the command palette, the backend-status probe and the preferences store.

## Server-side

The Overview runs seven database queries in parallel, each with a limit or a count, and no backend call. It therefore renders even while the Render API is asleep. Backend-dependent cards load on the client, with the cold-start state.

## Navigation timing (indicative)

In a local production build, workspaces loaded in 50–530 ms (`data/ui_phase46_report.json`). This excludes network latency and Render cold starts. Production timings will be measured by the owner's smoke test.
