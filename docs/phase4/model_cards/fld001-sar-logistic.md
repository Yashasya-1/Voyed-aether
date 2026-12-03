# Model card — SAR water — logistic regression (6 features)

* **Identifier / version:** `fld001-sar-logistic` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Per-pixel water probability
* **Algorithm:** Standardised logistic regression on VV, VH, VV−VH, Lee VV/VH, VH local SD
* **Training dataset:** sen1floods11-handlabeled@0300ea7f239fbc12
* **Training date:** 2026-12-03
* **Geographic validation scope:** Sen1Floods11 test events ['Bolivia', 'India'] (event holdout)
* **Temporal validation scope:** 2016–2019 flood events
* **Computational requirements:** CPU; seconds
* **Artefact:** {"path": "engines/aether_engines/earth_ai/models/artefacts/fld001_logistic.json", "format": "json", "sha256": "f8f84bbbd5e7070f2a9135c9d543a1e3b95bc2c925628160809ef96da045a6cb", "bytes": 676}

## Hyperparameters
```json
{
 "C": 1.0
}
```

## Validation metrics
```json
{
 "event_holdout_test": {
  "n_chips": 83,
  "abstained_chips": 0,
  "coverage": 1.0,
  "tp": 1703332,
  "fp": 709207,
  "fn": 598181,
  "tn": 14766129,
  "iou": 0.5657556996333103,
  "precision": 0.7060329387421301,
  "recall": 0.7400922784272781,
  "far": 0.2939670612578698,
  "area_error_km2": 10.096996086626886,
  "reference_area_km2": 208.88222166730904,
  "f1": 0.7226615234621935,
  "iou_95ci_chip_bootstrap": [
   0.48229140069027177,
   0.6341138240427046
  ]
 },
 "event_holdout_validation": {
  "n_chips": 108,
  "abstained_chips": 1,
  "coverage": 0.9908256880733946,
  "tp": 2021254,
  "fp": 1317340,
  "fn": 502961,
  "tn": 22748137,
  "iou": 0.5261551637292711,
  "precision": 0.6054207250117865,
  "recall": 0.800745578328312,
  "far": 0.3945792749882136,
  "area_error_km2": 75.79476442885263,
  "reference_area_km2": 238.8422347776942,
  "f1": 0.6895172604122017,
  "iou_95ci_chip_bootstrap": [
   0.4088511660292671,
   0.6243495867281315
  ]
 },
 "selection": {
  "criterion": "highest pooled IoU on validation events among methods with validation coverage >= 90% (test events never used for selection)",
  "selected": "ml_logistic"
 }
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): test IoU 0.57 (95 % CI 0.48–0.63), area error +5 %; best full-coverage method, but modest skill.
* Trained on Sen1Floods11 GRD σ° (dB); the API reads Planetary Computer RTC γ° — apply only after checking that domain shift.
* Labels include permanent water; flood-only skill not measured. 11 events; generalisation elsewhere unknown.

## References
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211

## Evidence
* `experiments/runs/20261203T033734Z_fld001_full`
