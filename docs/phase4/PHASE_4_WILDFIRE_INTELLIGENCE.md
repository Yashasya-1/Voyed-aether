# AETHER-FIR-001 — Wildfire Intelligence

Code: `engines/aether_engines/earth_ai/wildfire.py`; job `wildfire`; page `/earth/wildfire-intelligence`.

## Terminology (never mixed)

* **Satellite thermal detection** — a FIRMS VIIRS/MODIS point. It may be a vegetation fire, gas flare, industrial heat source or volcano.
* **Confirmed wildfire** — requires an authority or ground report. Not ingested in Phase 4.
* **Fire-weather danger** — a meteorological index (FWI). Not an ignition probability and not a spread prediction.

## Methods

* **Clustering** — detections grouped within 24-hour windows; DBSCAN on great-circle distance, ε = 750 m (≈ 2 VIIRS pixels). Each cluster: count, centroid, bounding box, first/last time, FRP sum/max, satellites.
* **Event tracking** — clusters linked to the nearest earlier event within 2 km and 36 h; event duration and the number of clusters are reported.
* **Asset proximity** — geodesic distance from asset geometry to cluster centroids (radius configurable, default 10 km). Exposure records are stored per asset.
* **Fire Weather Index System** — Van Wagner (1987): FFMC, DMC, DC, ISI, BUI, FWI, DSR, with latitude-dependent day-length factors (Lawson & Armitage 2008). Inputs: local-noon temperature, RH, 10 m wind (km/h) and 24-h rain. The job uses model fields from Open-Meteo with 60 past days as spin-up; a missing input or a date gap breaks the chain and restarts the codes.

## Verification

* The first record of the standard FWI test data (13 April, 17 °C, 42 %, 25 km/h, no rain, start-up 85/6/15) reproduces FFMC 87.69, DMC 8.55, DC 19.01, ISI 10.85, BUI 8.49, FWI 10.10 (unit test, ±0.01). The DC value follows directly from the published equation (15 + ½(0.36 × 19.8 + 0.9) = 19.014).
* Equations and day-length tables were compared line by line with the Canadian Forest Service `cffdrs_py` source (read, not executed: GPL-2). Two corrections came out of this: the ISI wind-function constant (19.115 already contains the 0.208 factor) and the DMC rain-phase constant form.

## Not done

Probabilistic fire susceptibility (no labelled fire-occurrence dataset with fuel information was assembled), fire spread (no fuel models), and validation of FWI danger classes for Indian fuels.
