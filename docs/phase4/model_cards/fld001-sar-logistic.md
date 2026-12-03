# Model card — SAR water — logistic regression (6 features)

* **Identifier / version:** `fld001-sar-logistic` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **experimental**
* **Scientific objective:** Per-pixel water probability
* **Algorithm:** Standardised logistic regression on VV, VH, VV−VH, Lee VV/VH, VH local SD
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU; seconds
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
* Trained artefact produced only by the event-holdout experiment (GitHub Actions); none bundled.

## References
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211

## Evidence
* none recorded
