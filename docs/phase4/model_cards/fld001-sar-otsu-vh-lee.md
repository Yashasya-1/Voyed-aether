# Model card — SAR water — global Otsu on Lee-filtered VH

* **Identifier / version:** `fld001-sar-otsu-vh-lee` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Open surface-water mapping
* **Algorithm:** Lee 7×7 → Otsu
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
  "tp": 1497210,
  "fp": 1109803,
  "fn": 202785,
  "tn": 3667158,
  "iou": 0.5328532513725186,
  "precision": 0.5743009336739019,
  "recall": 0.8807143550422207,
  "far": 0.4256990663260981,
  "area_error_km2": 81.54733383643185,
  "reference_area_km2": 155.04281031118057,
  "f1": 0.6952436587069261,
  "iou_95ci_chip_bootstrap": [
   0.3917302348152244,
   0.6710492140246606
  ]
 },
 "event_holdout_validation": {
  "n_chips": 54,
  "abstained_chips": 55,
  "coverage": 0.4954128440366973,
  "tp": 1739910,
  "fp": 1816908,
  "fn": 269044,
  "tn": 9793117,
  "iou": 0.4547759433037574,
  "precision": 0.48917599944669643,
  "recall": 0.8660775707159049,
  "far": 0.5108240005533036,
  "area_error_km2": 145.3306519612753,
  "reference_area_km2": 188.36917223049485,
  "f1": 0.6252178493836973,
  "iou_95ci_chip_bootstrap": [
   0.3431969660829522,
   0.5726750755265794
  ]
 },
 "sen1floods11_sample_chip": {
  "iou": 0.5938117102601068,
  "f1": 0.7451466273430731,
  "precision": 0.796693919347236,
  "recall": 0.699864353537517,
  "far": 0.203306080652764
 },
 "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): abstained on 60 % of test chips (not bimodal); IoU 0.53 on the chips it mapped, where logistic regression scored 0.68.

## References
* Otsu (1979)
* Lee (1980)

## Evidence
* `experiments/runs/20261203T050711Z_fld001_sample`
* `experiments/runs/20261203T050717Z_fld001_full`
