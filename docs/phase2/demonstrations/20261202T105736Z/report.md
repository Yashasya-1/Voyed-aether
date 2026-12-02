# Phase 2 demonstrations — 20261202T105736Z

| Demo | Title | Status |
|---|---|---|
| A | Earth atmospheric analysis (India) | **BLOCKED** |
| B | Satellite Earth observation (Sentinel-2 NDVI/NDWI) | **BLOCKED** |
| C | Current space weather | **BLOCKED** |
| D | Historical geomagnetic storm (May 2024) | **BLOCKED** |
| E | Orbital visualisation data | **BLOCKED** |
| F | Environmental anomaly detection (Delhi heatwave 2024) | **BLOCKED** |

## A. Earth atmospheric analysis (India) — BLOCKED
Blocker: `UpstreamUnavailable: open-meteo: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## B. Satellite Earth observation (Sentinel-2 NDVI/NDWI) — BLOCKED
Blocker: `UpstreamUnavailable: earth-search-s2: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## C. Current space weather — BLOCKED
Blocker: `UpstreamUnavailable: noaa-swpc: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## D. Historical geomagnetic storm (May 2024) — BLOCKED
Blocker: `UpstreamUnavailable: gfz-kp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## E. Orbital visualisation data — BLOCKED
Blocker: `No element sets retrieved from CelesTrak: 25544: celestrak-gp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host); 20580: celestrak-gp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host); 44804: celestrak-gp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host); 41752: celestrak-gp: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## F. Environmental anomaly detection (Delhi heatwave 2024) — BLOCKED
Blocker: `UpstreamUnavailable: nasa-power: ProxyError: 403 Forbidden (agent proxy: no rule or network setting allows this host)`

## Connections

| Source | URL | Status | HTTP | ms |
|---|---|---|---|---|
| open-meteo | https://api.open-meteo.com/v1/gfs?latitude=23.1815&longitude=79.9864&hourly=temperature_2m | failed | None | 1472 |
| earth-search-s2 | https://earth-search.aws.element84.com/v1/search | failed | None | 1330 |
| noaa-swpc | https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json | failed | None | 1338 |
| gfz-kp | https://kp.gfz.de/app/json/?start=2024-05-10T00%3A00%3A00Z&end=2024-05-12T21%3A00%3A00Z&in | failed | None | 1346 |
| celestrak-gp | https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=json | failed | None | 2296 |
| celestrak-gp | https://celestrak.org/NORAD/elements/gp.php?CATNR=20580&FORMAT=json | failed | None | 4004 |
| celestrak-gp | https://celestrak.org/NORAD/elements/gp.php?CATNR=44804&FORMAT=json | failed | None | 4002 |
| celestrak-gp | https://celestrak.org/NORAD/elements/gp.php?CATNR=41752&FORMAT=json | failed | None | 4020 |
| nasa-power | https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX%2CPRECTOTCORR%2CPS | failed | None | 1331 |
