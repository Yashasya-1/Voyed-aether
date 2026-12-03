# Model card — Optical water — AWEInsh > 0

* **Identifier / version:** `fld001-optical-awei-nsh` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** Open water from Sentinel-2
* **Algorithm:** AWEInsh threshold 0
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
  "iou": 0.7173455520679246,
  "f1": 0.8354120126891645,
  "precision": 0.8196559116143571,
  "recall": 0.8517857397860825,
  "far": 0.18034408838564284
 },
 "note": "n = 1 real chip; not a generalisation estimate"
}
```

## Known limitations
* Clouds/shadows block the view; L1C TOA differs from the surface-reflectance calibration.

## References
* Feyisa et al. (2014)

## Evidence
* `experiments/runs/20261203T033728Z_fld001_sample`
