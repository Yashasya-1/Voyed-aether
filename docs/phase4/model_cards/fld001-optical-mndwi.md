# Model card — Optical water — MNDWI > 0

* **Identifier / version:** `fld001-optical-mndwi` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** Open water from Sentinel-2
* **Algorithm:** MNDWI threshold 0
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
{
 "sen1floods11_sample_chip": {
  "iou": 0.614581573401389,
  "f1": 0.7612889723579206,
  "precision": 0.6196119916804131,
  "recall": 0.9869621717337599,
  "far": 0.3803880083195869
 },
 "note": "n = 1 real chip; not a generalisation estimate"
}
```

## Known limitations
* Built-up and bright soil can exceed 0; clouds block the view.

## References
* Xu (2006)

## Evidence
* `experiments/runs/20261203T050711Z_fld001_sample`
