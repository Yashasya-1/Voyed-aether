# Model card — SAR water — random forest

* **Identifier / version:** `fld001-sar-random-forest` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Per-pixel water classification
* **Algorithm:** RandomForest 100 trees, depth 14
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
  "tp": 1794564,
  "fp": 1030690,
  "fn": 506949,
  "tn": 14444646,
  "iou": 0.5385518229231533,
  "precision": 0.6351867832060409,
  "recall": 0.7797322891506587,
  "far": 0.36481321679395906,
  "area_error_km2": 47.253136807620876,
  "reference_area_km2": 208.88222166730904,
  "f1": 0.7000762858932346,
  "iou_95ci_chip_bootstrap": [
   0.4572956771766948,
   0.6076452188861788
  ]
 },
 "event_holdout_validation": {
  "n_chips": 108,
  "abstained_chips": 1,
  "coverage": 0.9908256880733946,
  "tp": 2190140,
  "fp": 1950224,
  "fn": 334075,
  "tn": 22115253,
  "iou": 0.4894781222852742,
  "precision": 0.5289728149505696,
  "recall": 0.8676519234692766,
  "far": 0.4710271850494304,
  "area_error_km2": 150.25500324288038,
  "reference_area_km2": 238.8422347776942,
  "f1": 0.6572478171539418,
  "iou_95ci_chip_bootstrap": [
   0.3759080391692157,
   0.5818603767832062
  ]
 },
 "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"
}
```

## Known limitations
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): test IoU 0.54 (95 % CI 0.46–0.61) — no better than logistic regression; artefact not bundled.

## References
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211
* Breiman (2001)

## Evidence
* `experiments/runs/20261203T050717Z_fld001_full`
