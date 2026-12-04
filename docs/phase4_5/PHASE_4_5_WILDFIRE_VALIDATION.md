# Phase 4.5 — Wildfire Validation (FIR-001)

## Design

* **Active fire:** MODIS MOD14A1/MYD14A1 v6.1 daily FireMask, classes 7–9, read anonymously from Planetary Computer (no FIRMS key).
* **Reference:** MODIS MCD64A1 v6.1 monthly burned area (500 m).
* **Region and period:** Uttarakhand, 1 April – 31 May 2024 (the forest-fire season).
* **Questions:** what share of the engine's clusters and events fall on land later mapped as burned, and what share of burned patches the engine sees. Distances are checked against pyproj WGS84 geodesics. The spherical approximation differs by 0.52 %, at most 8 m at the 1.5 km matching distance.

## Independence

MCD64A1 uses MODIS active-fire observations inside its algorithm (Giglio et al. 2018). Agreement is therefore partly **by construction**, and the result is a **consistency check, not independent detection accuracy**. Thermal anomalies also include agricultural burning and industrial heat sources, and burned area misses small and understorey fires.

## Results

**First live run failed; no agreement rate exists.** Run `experiments/runs/20261203T164244Z_fir001_validation` found 68 MODIS MOD14A1 items for the region and period. Reading the first FireMask asset then failed with `RasterioIOError: HTTP response code: 403`: the collection-level access token did not authorise those blobs.

**Fix:** assets are now signed per blob through Planetary Computer's sign endpoint, with the collection token kept as a fallback (`research_datasets.pc_signed`). Re-run with suite `phase45`.

One part did complete: the distance check (2,000 random pairs). Spherical haversine vs the WGS84 geodesic differs by at most 0.54 % (median 0.16 %), within the expected flattening error.

## Product status

Clustering, tracking, proximity and the Canadian FWI are available. The FWI reproduces the standard test record. Operational detections need a FIRMS key on the server; without one, the API reports `credentials_missing` and never substitutes data. Scientific status: **Evaluation pending**.
