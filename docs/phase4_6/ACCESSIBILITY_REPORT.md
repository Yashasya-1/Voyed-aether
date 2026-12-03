# Phase 4.6 — Accessibility Report (target: WCAG 2.2 AA)

## Automated

`tests/e2e/ui_phase46.mjs` injects axe-core 4.14 into 18 pages: 16 workspaces plus a results page and a report. It runs the rule tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa` and `wcag22aa`. The Cesium WebGL canvas and its credit widgets are third-party and excluded. A light-theme pass is also run on Overview.

| Run | Violations |
|---|---|
| First run after the redesign | 35 rule hits (contrast 16, label-content-name-mismatch 16, target-size 3) |
| After the fixes below | **0** (dark) · **0** (light) |

The gate fails the e2e run on any violation, so regressions are caught in CI.

## Fixes made

| Issue | Fix |
|---|---|
| Faint text below 4.5:1 on raised surfaces | `faint` changed to `#8291a6` (dark) and `#5f6773` (light) |
| White on `#4f8ef7` buttons (3.4:1) | `accent-strong #2563eb` for filled buttons (5.2:1) |
| Tinted alert and warn badges | Dark `alert #ec7462`; light `warn #92400e`, `accent #1d4ed8` |
| Search button accessible name differed from visible text | Visible text "Search" (screen-reader-only on narrow screens) plus `aria-keyshortcuts` |
| Logo link `aria-label` mismatch | Screen-reader-only text instead of `aria-label` |
| Targets under 24 px (globe toolbar, inline links) | Padding and `min-h-6` |
| Workspace toggles overlapped Cesium controls | Moved to a toolbar strip above the map |

## Keyboard and semantics (verified by script)

* **Skip link:** the first Tab stop is "Skip to content", and Enter moves focus to `<main>`.
* **Command palette:** Ctrl/Cmd+K opens a dialog (`role=dialog`, combobox/listbox with `aria-activedescendant`); Escape closes it and focus returns to the opener.
* **Focus:** `:focus-visible` outlines throughout.
* **Live regions:** status and alert roles on loading, cold-start and error states.
* **Motion:** reduced motion is respected (OS setting and in-app preference).

## Not verified

* Screen-reader walkthroughs (NVDA, VoiceOver).
* Manual zoom to 400 %.
* The 3D globe is not accessible by its nature. Every value it shows is also available as text: the Earth inspector, asset lists and tables.

Automated checks find only part of the WCAG issues, so this is **not** a conformance claim.
