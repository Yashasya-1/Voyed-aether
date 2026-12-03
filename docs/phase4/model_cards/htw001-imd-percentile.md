# Model card — Heatwave criteria — IMD and percentile

* **Identifier / version:** `htw001-imd-percentile` / `0.1.0`
* **Engine:** AETHER-HTW-001
* **Status:** **software_tested**
* **Scientific objective:** Extreme-temperature days and heat waves at a location
* **Algorithm:** IMD departure/absolute criteria; Tx90p ≥ 3 days; heat index (Rothfusz); wet bulb (Stull)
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
* Normals from model reanalysis unless station data supplied.
* Single location; IMD declaration needs ≥ 2 stations.

## References
* IMD heat-wave criteria
* Perkins & Alexander (2013)
* Rothfusz (1990)
* Stull (2011)

## Evidence
* none recorded
