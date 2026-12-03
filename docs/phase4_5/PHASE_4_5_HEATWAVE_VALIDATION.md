# Phase 4.5 — Heatwave Validation (HTW-001)

## Design

* **Engine input:** station Tmax from NOAA ISD-Lite hourly reports, with 1991–2020 station normals from the same record. The engine requires at least 20 years of normals.
* **Reference:** sub-division heatwave spells that IMD's 2024 press releases state as **observed** ("have been prevailing since …"). Warnings and forecasts are excluded. Each spell is listed in the script with its date and URL.
* **Scope:** 10 stations in 9 IMD sub-divisions of north, west and east India (Delhi, Rajasthan, Gujarat, Madhya Pradesh, Uttar Pradesh, Odisha, West Bengal, Bihar), 1 April – 15 June 2024.

## Independence (read before quoting results)

The reference is **not fully independent**. IMD's declarations rest on IMD station observations, and ISD-Lite carries the reports of some of the same stations. The comparison therefore tests whether the engine's **implementation of the IMD criteria** reproduces IMD's declarations. It does not measure heatwave occurrence independently. Further caveats:

* IMD declares a sub-division heatwave when at least two stations meet the criteria, so a single station may legitimately miss it.
* Hourly maxima under-read Tmax, so departures are conservative.
* A detection outside the documented spells is reported as *unreferenced*, not as false.

## Results

**Pending.** The script (`scripts/experiments/htw001_validation.py`) and its bookkeeping are tested offline (`engines/tests/test_phase45_validations.py`, including the rule that a day needs afternoon reports to have a valid Tmax). The live run needs NODD access from the GitHub runner (suite `phase45`). No hit rate is reported.

## Product status

HTW-001 is available. Its formulas are checked against references: the IMD criteria table, the heat index and wet-bulb temperature. Scientific status: **Evaluation pending**.
