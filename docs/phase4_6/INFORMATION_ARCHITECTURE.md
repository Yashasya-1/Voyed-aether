# Phase 4.6 — Information Architecture

Source of truth: `apps/web/src/lib/navigation.ts`. That file also defines route-level access: every server page calls `requireModuleAccess(findByHref(…))`.

| # | Workspace | Landing | Tabs (pages) | Who |
|---|---|---|---|---|
| 01 | Overview | `/overview` | — | all |
| 02 | Earth Intelligence | `/earth` (map workspace) | Weather & forecasts, Flood, Severe weather, Wildfire, Heatwave, Cyclone, Drought, Environmental change, Satellite imagery, Historical events, Engines & evidence | all |
| 03 | Space Intelligence | `/space` (summary) | Space weather, Solar activity, Orbital monitoring | all |
| 04 | Infrastructure | `/infrastructure` | Terrestrial, Orbital, Groups, Monitoring, Compare, Register asset | all; register: analysts and above |
| 05 | Analysis | `/analysis` | New analysis, History, Forecast workspace, Advanced workspace | all; new and advanced: analysts and above |
| 06 | Alerts | `/alerts` | History, Environmental events, Notification settings | all |
| 07 | Reports | `/reports` | report detail `/reports/[id]` | all |
| 08 | Research | `/research` (capabilities) | Model registry, Model performance, Validation & experiments, Datasets, Methodology | all |
| 09 | Settings | `/settings` (account) | Preferences, Team, Organisations, Data integrations, System | team: org admins and above; the last three: super-admin |

## Principles

* **Tasks, not engines.** Labels describe what the user wants ("Flood", "Severe weather"). Engine IDs are search keywords and appear in scientific details.
* **One place per thing.** Alerts live in Alerts, system health in Settings, analyses in Analysis.
* **Planned modules are not advertised.** They remain reachable by URL and say honestly that they are planned (`hidden: true`).
* **Navigation reveals nothing about permissions.** Sections a role cannot use are not sent to the client at all.
