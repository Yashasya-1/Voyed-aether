# Phase 4.6 — Responsive Design Report

`ui_phase46.mjs` renders 18 pages at three viewports and measures horizontal overflow (`scrollWidth − innerWidth`).

| Viewport | Device class | Pages with horizontal overflow |
|---|---|---|
| 1440 × 900 | Desktop | 0 |
| 834 × 1112 (touch) | Tablet | 0 |
| 390 × 844 (touch) | Phone | 0 |

Screenshots of every page at every viewport are in `screenshots/after/` (`<page>-desktop|tablet|mobile.png`).

## Layout behaviour

| Element | Desktop | Tablet | Phone |
|---|---|---|---|
| Sidebar | Fixed, collapsible | Drawer (menu button) | Drawer |
| Topbar | Breadcrumbs, search, status, clock, primary action, bell, user | Clock hidden | Search icon only; primary action hidden |
| Workspace tabs | Row | Horizontal scroll | Horizontal scroll |
| Earth workspace | Controls · globe · inspector | Controls · globe; the inspector needs ≥ 1024 px | Globe with its built-in place/asset search; the controls panel needs ≥ 768 px |
| Overview | Globe and attention side by side; four figures in a row | Stacked; figures 2 × 2 | Stacked |
| Tables | Full | Scroll inside the panel | Scroll inside the panel (`min-w` set) |

## Known gaps

On phones, the Earth workspace shows the globe and its own search, but not the conditions inspector. Conditions for a place are reachable on a phone through the Weather & forecasts page. Wide tables scroll inside their panel rather than switching to a card layout.
