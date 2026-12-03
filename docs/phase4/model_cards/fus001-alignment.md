# Model card — Multimodal alignment and decision fusion

* **Identifier / version:** `fus001-alignment` / `0.1.0`
* **Engine:** AETHER-FUS-001
* **Status:** **software_tested**
* **Scientific objective:** Align layers without false precision; fuse detections
* **Algorithm:** aggregate fine→coarse; nearest coarse→fine with effective resolution; AND/OR/majority; naive Bayes only with validated POD/POFD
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
* Conditional-independence assumption in Bayesian fusion is often violated.

## References
* —

## Evidence
* none recorded
