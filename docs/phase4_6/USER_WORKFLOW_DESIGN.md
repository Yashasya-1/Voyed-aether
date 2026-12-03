# Phase 4.6 — User Workflow Design

Each workflow starts from the user's goal and never requires knowing an engine name. The click counts were taken by stepping through the implemented UI from the Overview page. They are design counts: they were not timed, and **no human usability testing has been done**.

| # | Task | Path | Clicks |
|---|---|---|---|
| 1 | Sign in | `/login` → email, password → Sign in (lands on Overview) | 1 |
| 2 | Understand the dashboard | Overview: 4 figures, where (globe), what needs attention, space weather now, what is happening, recent activity | 0 |
| 3 | Find a location | Earth → Find a place → result | 3 |
| 4 | View current conditions | (after 3) the inspector shows model values at the place, labelled *model output* | 0 |
| 5 | Find an asset | Ctrl+K → type name → Enter | 1 + typing |
| 6 | Register an asset | topbar "Register asset" on Infrastructure, or Infrastructure → Register asset → guided steps | 2 + form |
| 7 | Start an analysis | "New analysis" (topbar) → question → location → period → options → review → Run | 7 |
| 8 | Understand the results | Results page: status → *What we found* (one sentence) → limitations → evidence | 0 |
| 9 | Identify limitations | Shown on every result and report, never collapsed | 0 |
| 10 | Review an alert | Bell → Alerts → Acknowledge | 2 |
| 11 | Find a previous analysis | Analysis → Recent, or History, or Ctrl+K | 1–2 |
| 12 | Generate a report | Results → Report → Print / save as PDF | 2 |
| 13 | Access advanced information | "Advanced details", or Preferences → Research view | 1 |
| 14 | Change preferences | User menu → Preferences, or Settings → Preferences | 2 |
| 15 | Sign out | User menu → Sign out | 2 |

## Analysis wizard: objective → engine mapping

| Question | Runs as |
|---|---|
| Was the weather at a place unusual? | Background job `atmospheric_point` (ENV-001) |
| What do satellite images show about vegetation and water? | Background job `sentinel2_indices` |
| Was there a geomagnetic storm in a past period? | Background job `space_weather_history` (SW-001) |
| Flood, wildfire, heatwave, severe weather, drought, cyclone, land change | Hands off to the hazard workspace with the chosen location (interactive engines) |

The wizard validates the same limits as the API before submitting (point/area, period length, variables, reference period). Errors are shown inline next to the field.
