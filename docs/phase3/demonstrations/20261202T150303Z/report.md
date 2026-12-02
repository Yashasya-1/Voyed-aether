# Phase 3 demonstrations — 20261202T150303Z

| Demo | Title | Status |
|---|---|---|
| A | Solar farm, Rajasthan | **BLOCKED** |
| B | Airport (VIJP) wind components | **BLOCKED** |
| C | Highway as a line (extent, terrain, rain) | **BLOCKED** |
| D | Satellite (ISS) propagation + space weather | **BLOCKED** |
| E | Atmospheric drag sensitivity (hypothetical CubeSat) | **PASS** |
| F | Monitoring → alert | **BLOCKED** |
| G | Organisation security | **PASS** |
| H | Insufficient information | **PARTIAL** |

## A. Solar farm, Rajasthan — BLOCKED
Blocker: `Open-Meteo: open-meteo: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## B. Airport (VIJP) wind components — BLOCKED
Blocker: `Open-Meteo: open-meteo: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## C. Highway as a line (extent, terrain, rain) — BLOCKED
Blocker: `Open-Meteo: open-meteo: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## D. Satellite (ISS) propagation + space weather — BLOCKED
Blocker: `CelesTrak: celestrak-gp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## E. Atmospheric drag sensitivity (hypothetical CubeSat) — PASS
- ✅ solar-minimum density at 400 km in plausible range
- ✅ storm-time solar-max density > 10× quiet solar-min (strong solar/geomagnetic control) — ×19.2
- ✅ sensitivity elasticities (ρ,Cd,A: 1; v: 2; m: −1)
- ✅ first-order 1σ uncertainty dominated by density — 0.37
- ✅ dimensional consistency

## F. Monitoring → alert — BLOCKED
Blocker: `Open-Meteo: open-meteo: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## G. Organisation security — PASS
- ✅ org B / role boundary: retrieve
- ✅ org B / role boundary: list
- ✅ org B / role boundary: map
- ✅ org B / role boundary: modify
- ✅ org B / role boundary: parameters
- ✅ org B / role boundary: archive
- ✅ org B / role boundary: analyse
- ✅ org B / role boundary: monitor
- ✅ org B / role boundary: export
- ✅ org B / role boundary: history
- ✅ org B / role boundary: compare
- ✅ org B / role boundary: register into A
- ✅ org B / role boundary: A cannot read B
- ✅ org B / role boundary: viewer cannot modify
- ✅ org B / role boundary: no token

## H. Insufficient information — PARTIAL
- ✅ missing parameters listed at registration
- ✅ unsupported analyses declared at registration
- ✅ exposure BLOCKED by unreachable provider — abstention verified at registration level only

## Upstream connections

| Source | Status | HTTP | ms |
|---|---|---|---|
| open-meteo | failed | None | 2561 |
| open-meteo | failed | None | 3103 |
| open-meteo | failed | None | 3094 |
| celestrak-gp | failed | None | 4288 |
| open-meteo | failed | None | 3109 |
| open-meteo | failed | None | 3096 |
