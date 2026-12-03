# Model card — Thermal-anomaly clustering and tracking

* **Identifier / version:** `fir001-clustering` / `0.1.0`
* **Engine:** AETHER-FIR-001
* **Status:** **software_tested**
* **Scientific objective:** Group FIRMS detections into clusters/events
* **Algorithm:** DBSCAN (haversine, 750 m) per 24 h window; nearest linking ≤ 2 km / 36 h
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU
* **Artefact:** none bundled

## Hyperparameters
```json
{}
```

## Validation metrics
```json
{}
```

## Known limitations
* Detections are thermal anomalies, not confirmed fires.
* No spread prediction.

## References
* Ester et al. (1996)

## Evidence
* none recorded
