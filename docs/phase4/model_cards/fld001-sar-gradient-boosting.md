# Model card — SAR water — histogram gradient boosting

* **Identifier / version:** `fld001-sar-gradient-boosting` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Per-pixel water classification
* **Algorithm:** HistGradientBoosting 200 iterations
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** Sen1Floods11 event holdout — validation ['Paraguay', 'Sri-Lanka'], test ['Bolivia', 'India'] (446 GRD chips, 11 events)
* **Temporal validation scope:** 2016–2019 flood events
* **Computational requirements:** CPU; ~1 min training
* **Artefact:** none bundled

## Hyperparameters
```json
{}
```

## Validation metrics
```json
{
 "event_holdout_test": {
  "n_chips": 83,
  "abstained_chips": 0,
  "coverage": 1.0,
  "tp": 1791509,
  "fp": 1016013,
  "fn": 510004,
  "tn": 14459323,
  "iou": 0.5400135522675632,
  "precision": 0.6381104048338713,
  "recall": 0.7784049014713365,
  "far": 0.36188959516612873,
  "area_error_km2": 45.661883231785694,
  "reference_area_km2": 208.88222166730904,
  "f1": 0.7013101299951947,
  "iou_95ci_chip_bootstrap": [
   0.4586284446611775,
   0.6090285033595338
  ]
 },
 "event_holdout_validation": {
  "n_chips": 108,
  "abstained_chips": 1,
  "coverage": 0.9908256880733946,
  "tp": 2201727,
  "fp": 1969668,
  "fn": 322488,
  "tn": 22095809,
  "iou": 0.48993865661389047,
  "precision": 0.5278155149536307,
  "recall": 0.8722422614555416,
  "far": 0.4721844850463694,
  "area_error_km2": 153.01269668824514,
  "reference_area_km2": 238.8422347776942,
  "f1": 0.6576628567076039,
  "iou_95ci_chip_bootstrap": [
   0.3765910696652385,
   0.5820948314624663
  ]
 },
 "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"
}
```

## Known limitations
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): test IoU 0.54 (95 % CI 0.46–0.61) — no better than logistic regression; artefact not bundled.

## References
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211

## Evidence
* `experiments/runs/20261203T033734Z_fld001_full`
