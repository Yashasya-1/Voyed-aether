# Phase 4.6 — Route Migration Matrix

Permanent redirects are defined in `apps/web/src/lib/route-redirects.ts` and applied in `next.config.ts`. A unit test checks that every destination exists in the navigation. Six of them are also checked end to end.

| Old route (≤ v0.4.5) | New route | Method |
|---|---|---|
| `/dashboard` | `/overview` | 308 |
| `/overview/active-alerts` | `/alerts` | 308 |
| `/infrastructure/alerts` | `/alerts` | 308 |
| `/infrastructure/asset-registry` | `/infrastructure/terrestrial` | 308 |
| `/research/analysis-history` | `/analysis/history` | 308 (page moved) |
| `/research/scientific-workspace` | `/analysis/advanced` | 308 (page moved) |
| `/research/dataset-explorer` | `/research/datasets` | 308 |
| `/research/scientific-reports` | `/reports` | 308 |
| `/earth/forecast-workspace` | `/analysis/forecast` | 308 (page moved) |
| `/earth/weather-forecasting` | `/earth/atmospheric-analysis` | 308 |
| `/space/geomagnetic-activity` | `/space/space-weather` | 308 |
| `/administration/settings` | `/settings` | 308 |
| `/administration/user-management` | `/settings/team` | 308 |
| `/administration/organisation-management` | `/settings/organisation` | 308 |
| `/administration/data-sources` | `/settings/integrations` | 308 |
| `/administration/system-health` | `/settings/system` | 308 |

## New routes

`/earth`, `/space`, `/analysis`, `/analysis/new`, `/analysis/[id]`, `/alerts`, `/alerts/history`, `/alerts/events`, `/alerts/preferences`, `/reports`, `/reports/[id]`, `/research`, `/research/validation`, `/research/datasets`, `/research/methodology`, `/settings/preferences`.

Unchanged: every `/earth/*`, `/space/*` and `/infrastructure/*` module page, and the auth routes. The default after sign-in is now `/overview`, and `safeNextPath` falls back to it.
