# Phase 4.6 — UI/UX Initial Audit (v0.4.5-core)

The audit was carried out on the v0.4.5-core build. Screenshots are in `screenshots/before/`. They are the Phase 1–4 screenshots taken by the e2e browser runs.

| # | Finding | Severity | Addressed by |
|---|---|---|---|
| A1 | Six sidebar sections with 44 items, many of them engine names (`AETHER-FLD-001`) or planned modules | High | Nine task-based workspaces; engine IDs moved to search keywords; planned modules hidden |
| A2 | "Mission Control" mixed Earth and space through a toggle and showed system and data-source tables to every user | High | Overview answers *what, where, which assets, what needs attention*; system status moved to Settings → System |
| A3 | No global search | High | Ctrl/Cmd+K command palette (pages, actions, assets, analyses, satellites, models; results under RLS) |
| A4 | Each page had its own loading and error wording; a sleeping backend looked like an outage | High | One state vocabulary; cold-start detection with bounded automatic retry and a topbar service indicator |
| A5 | Analyses were started from a "Scientific Workspace" that required knowing the engine | High | Six-step wizard that starts from the user's question |
| A6 | Results were rendered inline in the workspace; no permanent URL and no report | Medium | `/analysis/[id]` standard results page and `/reports/[id]` printable report |
| A7 | Alerts were split across Overview and Infrastructure | Medium | Alerts workspace (active, history, events, notification settings) |
| A8 | Scientific status ("partial", "experimental") was mixed with whether a capability actually runs | Medium | Capability matrix with two axes |
| A9 | Dark theme only; several text tokens below WCAG AA (for example `#718096` on `#19222d` = 4.0:1) | Medium | Light and system themes; tokens corrected (≥ 4.5:1) |
| A10 | Infrastructure overview map always failed (422) | High (defect) | API and database limit fixed |
| A11 | Asset tabs used internal names ("Exposure analysis", "Historical") | Low | Relabelled to Environmental exposure, Conditions & forecasts, Engineering specifications, History, Evidence |
| A12 | Old URLs bookmarked by users | — | 16 permanent redirects |

Preserved: every Phase 1–4 page and API integration. All 118 earlier e2e checks still pass, with markers updated for renamed headings.
