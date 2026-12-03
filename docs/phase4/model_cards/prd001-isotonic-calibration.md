# Model card — Probability calibration (isotonic) with gate

* **Identifier / version:** `prd001-isotonic-calibration` / `0.1.0`
* **Engine:** AETHER-PRD-001
* **Status:** **software_tested**
* **Scientific objective:** Issue probabilities only when calibrated
* **Algorithm:** isotonic regression fitted on one period, evaluated on a later period; ECE ≤ 0.05 and n ≥ 200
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
* No real calibration record exists yet, so no probabilities are issued in Phase 4.

## References
* Zadrozny & Elkan (2002)
* Wilks (2019)

## Evidence
* none recorded
