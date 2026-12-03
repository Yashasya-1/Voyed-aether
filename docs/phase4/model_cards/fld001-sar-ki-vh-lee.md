# Model card — SAR water — Kittler–Illingworth on Lee-filtered VH

* **Identifier / version:** `fld001-sar-ki-vh-lee` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Open surface-water mapping
* **Algorithm:** Lee 7×7 → minimum-error threshold
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** Sen1Floods11 event holdout — validation ['Paraguay', 'Sri-Lanka'], test ['Bolivia', 'India'] (446 GRD chips, 11 events)
* **Temporal validation scope:** 2016–2019 flood events
* **Computational requirements:** CPU; < 1 s per chip
* **Artefact:** none bundled

## Hyperparameters
```json
{}
```

## Validation metrics
```json
{
 "event_holdout_test": {
  "n_chips": 33,
  "abstained_chips": 50,
  "coverage": 0.39759036144578314,
  "tp": 1373811,
  "fp": 1585088,
  "fn": 326184,
  "tn": 3191873,
  "iou": 0.4181967396257568,
  "precision": 0.46429803788503765,
  "recall": 0.8081264944896897,
  "far": 0.5357019621149623,
  "area_error_km2": 113.46101822147493,
  "reference_area_km2": 155.04281031118057,
  "f1": 0.5897584276439858,
  "iou_95ci_chip_bootstrap": [
   0.26017055916639886,
   0.5770929153502097
  ]
 },
 "event_holdout_validation": {
  "n_chips": 54,
  "abstained_chips": 55,
  "coverage": 0.4954128440366973,
  "tp": 1418191,
  "fp": 1217759,
  "fn": 590763,
  "tn": 10392266,
  "iou": 0.43951569290482295,
  "precision": 0.5380189305563459,
  "recall": 0.7059350288757233,
  "far": 0.4619810694436541,
  "area_error_km2": 62.853091284930784,
  "reference_area_km2": 188.36917223049485,
  "f1": 0.6106438367725145,
  "iou_95ci_chip_bootstrap": [
   0.3039551295269747,
   0.595166379678881
  ]
 },
 "sen1floods11_sample_chip": {
  "iou": 0.5321502498450829,
  "f1": 0.6946449930728257,
  "precision": 0.8741282973101746,
  "recall": 0.576311844077961,
  "far": 0.12587170268982545
 },
 "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): abstained on 60 % of test chips; IoU 0.42 on the chips it mapped (logistic regression 0.68 on the same chips).

## References
* Kittler & Illingworth (1986)

## Evidence
* `experiments/runs/20261203T050711Z_fld001_sample`
* `experiments/runs/20261203T050717Z_fld001_full`
