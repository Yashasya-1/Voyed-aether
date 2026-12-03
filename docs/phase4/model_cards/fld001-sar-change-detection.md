# Model card — SAR flood — log-ratio change detection

* **Identifier / version:** `fld001-sar-change-detection` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** New water relative to a pre-event image
* **Algorithm:** post water (threshold) ∧ Δσ° ≤ −3 dB ∧ not water before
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
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.
* Requires a pre-event image from the same orbit/geometry.

## References
* Twele et al. (2016)

## Evidence
* none recorded
