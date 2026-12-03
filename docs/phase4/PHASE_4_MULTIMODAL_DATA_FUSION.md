# AETHER-FUS-001 — Multimodal Data Fusion

Code: `engines/aether_engines/earth_ai/fusion.py`; job `data_fusion`.

## Rules

* **Spatial** — each layer declares its native resolution. Finer → coarser grid: aggregation (mean; fraction for binary; mode for categorical). Coarser → finer grid: nearest-neighbour replication, and the layer keeps its **native resolution as its effective resolution**. Bilinear smoothing of coarse fields is refused unless explicitly requested, and then flagged. The stack reports the coarsest effective resolution and states that derived products must not be shown more precisely.
* **Temporal** — for each variable the acquisition/valid time nearest the target time within a tolerance is selected; |Δt| and latency are recorded; out-of-tolerance layers are excluded and listed.
* **Provenance** — every aligned layer keeps its provenance, kind (observed, satellite-derived, model output, forecast, reanalysis, static) and method.
* **Decision fusion** — AND / OR / majority of binary detections; ties are left undecided; a disagreement map and fraction are returned.
* **Bayesian fusion** — naive Bayes with conditional independence, allowed only when every source has validated POD/POFD and a documented prior; refused otherwise.

## Real-data demonstration (Demo E)

Sentinel-1 water (FLD-001, 17 Sept 2019) and Sentinel-2 MNDWI water (18 Sept 2019, 28 h later) from the Sen1Floods11 chip were aligned to a 0.0005° grid (≈ 49 m) by fraction aggregation. Sources disagree on 24.6 % of cells observed by both; their AND-fused map has IoU 0.597 against the hand label. NWP precipitation and DEM layers are added by the API job when Planetary Computer and Open-Meteo are reachable (blocked here).

Status: software tested; partially demonstrated on real data.
