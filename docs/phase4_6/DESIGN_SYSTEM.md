# Phase 4.6 — Design System

Implemented as Tailwind v4 `@theme` tokens in `apps/web/src/app/globals.css`. The dark theme is the default; light and system themes are available. The theme is applied before first paint by an inline script, so there is no flash.

## Colour

| Token | Dark | Light | Use |
|---|---|---|---|
| `bg` / `panel` / `panel-2` | `#0b0f14` / `#131a23` / `#19222d` | `#f6f7f9` / `#ffffff` / `#f1f4f8` | Surfaces |
| `fg` / `muted` / `faint` | — / `#a1adbc` / **`#8291a6`** | — / `#4b5563` / **`#5f6773`** | Text (faint was changed for AA) |
| `accent` | `#4f8ef7` | **`#1d4ed8`** | Links, focus, selection |
| `accent-strong` | `#2563eb` | `#2563eb` | Filled buttons (white text 5.2:1) |
| `ok` / `warn` / `alert` | `#3fb67a` / `#d9a23a` / **`#ec7462`** | `#15803d` / **`#92400e`** / `#c2410c` | Status only, never decoration |
| `cyan`, `forecast` (violet) | — | — | Secondary accent; forecast data class |

Colour never carries meaning alone. Status uses an icon or a shape plus text (for example the service indicator, job states and badges).

## Type, space, shape

The type scale uses `--text-2xs` to `xl`; numbers use `.num` (tabular figures). Spacing follows the Tailwind 4-px scale. Layout tokens are `--sidebar-w`, `--topbar-h` and `--content-max`. Radii use `--radius-sm` and `--radius-md`. Headings are moderate: the page title is `text-xl`.

## Motion

Motion is limited to state changes: the skeleton shimmer, the cold-start pulse and spinners. `prefers-reduced-motion`, or the Reduce motion preference, removes animation and transitions.

## Data classes

Data classes are observed, forecast, historical, derived and simulated. Each has a fixed badge colour (`DataClassBadge`) and appears wherever a value is shown.

## Restrictions honoured

There are no gradients beyond the skeleton, no glassmorphism except the topbar backdrop blur, no neon and no oversized headings. No composite "risk score" is ever displayed.
