# Phase 3 — Demonstration Results

Runner: `scripts/run_phase3_demonstrations.py`. The whole platform runs in-process with **live** network access to the scientific providers: real FastAPI routers and engines, against a throwaway PostgreSQL + PostGIS database with all migrations and RLS policies, plus two test organisations.

- **Latest build-environment run:** `docs/phase3/demonstrations/20261202T150303Z/report.md`.
- **Earlier run:** `20261202T145400Z`, made before the terrain and storage changes; same statuses.

| Demo | Scenario | Status here | Reason / evidence |
|---|---|---|---|
| A | Solar farm, Bhadla area, Rajasthan — approximate DEMONSTRATION polygon; 4 HYPOTHETICAL thresholds; current, forecast and 30-year climatology | **BLOCKED** | Open-Meteo: proxy 403 |
| B | Jaipur International (VIJP) — wind speed/direction, temperature, visibility, precipitation; crosswind components for runway 09/27 | **BLOCKED** | Open-Meteo: proxy 403 |
| C | Jaipur–Kishangarh corridor as a LINE (~100 km) — exposure across the extent, DEM terrain profile, precipitation | **BLOCKED** | Open-Meteo: proxy 403 |
| D | ISS (NORAD 25544) — CelesTrak registration, 24 h propagation, GFZ Kp/F10.7/Ap context, NRLMSIS along track | **BLOCKED** | CelesTrak: proxy 403 |
| E | Drag sensitivity — HYPOTHETICAL 6U CubeSat (12 kg, 0.06 m², C_d 2.2) at 400 km; NRLMSIS 2.0 scenarios + static reference | **PASS** | 5/5 checks; storm/quiet density ratio ×19.2; first-order 1σ acceleration uncertainty 37 % |
| F | Monitoring → exceedance → deduplicated alert → visible to the organisation, invisible to the other | **BLOCKED** | Open-Meteo: proxy 403 |
| G | Organisation security, two organisations | **PASS** | 15/15 boundary checks |
| H | Asset without engineering parameters | **PARTIAL** | Abstention verified at registration (missing parameters and unavailable analyses listed); the live exposure step is blocked |

## Data and assumptions used (as recorded in the assets themselves)

- **Demo A.** The polygon is labelled "APPROXIMATE DEMONSTRATION BOUNDARY". It is not the surveyed boundary of any plant. All four thresholds are `research_assumption` values labelled HYPOTHETICAL. The module temperature coefficient and the mounting are recorded as **unknown**.
- **Demo B.**
  - Runway 09/27 true heading 84.0°: the geodesic azimuth 84.01° is computed from published runway-end coordinates (airport-data.com) and agrees with 83.99° true at flightplandatabase.com.
  - Recorded as `public_source` with the note **"not verified against AIP India"**.
  - Length 3,407 m and elevation 385 m are from Wikipedia (citing the Airports Authority of India).
  - The visibility threshold is hypothetical.
  - The components are illustrative and **no operational clearance** is given.
- **Demo C.** The line is an approximate corridor, not the surveyed alignment of NH-48. Surface-water proximity is reported as **not integrated**. No structural claims are made.
- **Demo D.** Orbital elements come from the public catalogue. Positions are SGP4 estimates, labelled not tracking. Space-weather indices are labelled general context.
- **Demo E.** The spacecraft is explicitly hypothetical. Drivers are labelled scenario values. The results are not a decay prediction.
- **Demo F.** To exercise the alert path with **real** data, the threshold is set to ⌊forecast max⌋ − 1 °C and labelled *"Demonstration threshold derived from the forecast itself; NOT an engineering limit."* Display in the web app is covered separately by the e2e browser test, which shows a clearly labelled `[E2E TEST FIXTURE]` alert on the alerts page.

## Software-level evidence for the blocked paths (simulated upstream; not scientific validation)

The same code paths pass with SIMULATED upstream responses in `services/api/tests/test_phase3_infrastructure.py`:

- current/forecast exposure with threshold exceedance and lead time;
- line sampling with terrain gradient;
- monitoring with deduplication, acknowledgement and cooldown;
- spacecraft registration, orbital exposure, drag abstention and preliminary drag;
- the insufficient-information path.

The e2e run (92/92) confirms that with the network blocked, exposure and monitoring **fail explicitly** with `upstream_unavailable`. The failed execution is recorded, and no substitute data appear.

## How to run with real data

- **GitHub:** Actions → **Scientific demonstrations (live data)** → *Run workflow*, then download the `scientific-demonstrations` artifact. Optionally add a `FIRMS_MAP_KEY` repository secret for the fire layers.
- **Linux or WSL with PostgreSQL 16 + PostGIS:** `python scripts/run_phase3_demonstrations.py`.
