# Model card — SAR water — Kittler–Illingworth on Lee-filtered VH

* **Identifier / version:** `fld001-sar-ki-vh-lee` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** Open surface-water mapping
* **Algorithm:** Lee 7×7 → minimum-error threshold
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU; < 1 s per chip
* **Artefact:** none bundled

## Hyperparameters
```json
{}
```

## Validation metrics
```json
{
 "sen1floods11_sample_chip": {
  "iou": 0.5321502498450829,
  "f1": 0.6946449930728257,
  "precision": 0.8741282973101746,
  "recall": 0.576311844077961,
  "far": 0.12587170268982545
 },
 "note": "n = 1 real chip; not a generalisation estimate"
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.

## References
* Kittler & Illingworth (1986)

## Evidence
* `experiments/runs/20261203T021409Z_fld001_sample`
