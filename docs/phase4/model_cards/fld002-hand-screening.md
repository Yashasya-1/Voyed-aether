# Model card — Static flood susceptibility — HAND classes

* **Identifier / version:** `fld002-hand-screening` / `0.1.0`
* **Engine:** AETHER-FLD-002
* **Status:** **software_tested**
* **Scientific objective:** Terrain-based relative susceptibility (not a forecast)
* **Algorithm:** priority-flood fill → D8 → accumulation → HAND, TWI; classes 5/15 m
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU; ≤ 1 M cells in-process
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
* Not calibrated against observed floods.
* Ignores defences, rainfall and river state.

## References
* Rennó et al. (2008)
* Nobre et al. (2011)
* Barnes et al. (2014)
* Beven & Kirkby (1979)

## Evidence
* none recorded
