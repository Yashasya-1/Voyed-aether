# Model card — Canadian Fire Weather Index System

* **Identifier / version:** `fir001-fwi` / `0.1.0`
* **Engine:** AETHER-FIR-001
* **Status:** **software_tested**
* **Scientific objective:** Fire-weather danger indices
* **Algorithm:** Van Wagner (1987) equations with latitude-adjusted day lengths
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
* Not validated for Indian fuels.
* Equations cross-checked against CFS cffdrs source; first standard test record reproduced to 0.01.

## References
* Van Wagner (1987)
* Lawson & Armitage (2008)

## Evidence
* none recorded
