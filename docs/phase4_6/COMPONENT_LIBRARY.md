# Phase 4.6 — Component Library

All paths are relative to `apps/web/src/components/`.

| Component | File | Purpose / contract |
|---|---|---|
| `AppShell`, `useShell` | `shell/app-shell.tsx` | Sidebar + topbar (breadcrumbs, search, service status, UTC clock, primary action, alerts bell, user menu). Gives role-filtered sections and a user summary to client components. |
| `Sidebar` | `shell/sidebar.tsx` | Nine workspaces, organisation switcher, collapse (persisted), mobile drawer |
| `PageHeader` | `shell/page-header.tsx` | Title → one-sentence purpose → actions → `WorkspaceNav` tabs; status chip only for pages that are not fully operational |
| `CommandPalette` | `shell/command-palette.tsx` | Ctrl/Cmd+K. Local pages and actions plus remote assets, analyses, satellites and models through the RLS bridge. Arrow keys, Enter, Escape; focus is kept in the dialog and restored on close. |
| `BackendStatus` | `shell/backend-status.tsx` | Polls `/api/aether/health`: online / starting / unavailable, shown by shape and text |
| `LoadingState`, `EmptyState`, `ErrorState`, `DataState` | `system/states.tsx` | The only loading, empty and error vocabulary. `ErrorState` maps a `FailureKind` (backend starting, unavailable, unauthorised, forbidden, not found, invalid, provider unavailable, error) to a title, an explanation, a retry action and the cold-start countdown. |
| `JobStateBadge`, `jobDisplayState` | `system/states.tsx` | Queued, running, retrying, interrupted, failed, completed, cancelled, each with a plain explanation |
| `ScientificDetails` | `system/science.tsx` | Standard/research disclosure; opens by default in research view |
| `ScientificInfo` | `system/science.tsx` | Type of value, source, method, status, retrieval time, limitations (always visible) |
| `Metric` | `system/science.tsx` | Large figure with label and sub-text; optional link |
| `SpaceSummary` | `space/space-summary.tsx` | Plain-language NOAA R/S/G scales, with Kp evidence in the details |
| `EarthWorkspace` | `earth/earth-workspace.tsx` | Three panels (controls, globe, inspector), collapsible panels, full screen |
| `AnalysisWizard` | `analysis/wizard.tsx` | Objective → location → period → options → review → run |
| `AnalysisResultView` | `analysis/result-view.tsx` | Standard results template |
| `ReportDocument` | `reports/report-document.tsx` | Branded printable report |
| `CapabilityMatrix`, `ValidationView`, `DatasetsView` | `research/capabilities.tsx` | Research workspace |
| `PreferencesForm` | `settings/preferences-form.tsx` | Theme, view and motion preferences |
| Existing primitives | `ui/*`, `data/*` | `Button` (`accent-strong`), `Badge`, `Panel`, `Input`, `Label`, `DataClassBadge`, `SeriesChart`, … |

## Hooks

* `useAether(path)`: fetch through the bridge. Returns `{data, error, kind, retryIn, reload}` and retries automatically while the backend is starting (5–20 s steps, 120 s budget).
* `usePreferences()` / `setPreferences()`: per-browser display preferences in `localStorage`, read with a safe default.
