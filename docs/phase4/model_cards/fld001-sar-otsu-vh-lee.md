# Model card — SAR water — global Otsu on Lee-filtered VH

* **Identifier / version:** `fld001-sar-otsu-vh-lee` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** Open surface-water mapping
* **Algorithm:** Lee 7×7 → Otsu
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
  "iou": 0.5938117102601068,
  "f1": 0.7451466273430731,
  "precision": 0.796693919347236,
  "recall": 0.699864353537517,
  "far": 0.203306080652764
 },
 "note": "n = 1 real chip; not a generalisation estimate"
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.

## References
* Otsu (1979)
* Lee (1980)

## Evidence
* `experiments/runs/20261203T021409Z_fld001_sample`
