# Model card — SAR water — split-based Otsu on Lee-filtered VH

* **Identifier / version:** `fld001-sar-splitbased-otsu-vh` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **scientifically_evaluated**
* **Scientific objective:** Open surface-water mapping from Sentinel-1 VH backscatter
* **Algorithm:** Lee 7×7 → bimodal tiles (GMM Ashman D > 2) → Otsu threshold
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** Sen1Floods11 event holdout — validation ['Paraguay', 'Sri-Lanka'], test ['Bolivia', 'India'] (446 GRD chips, 11 events)
* **Temporal validation scope:** 2016–2019 flood events
* **Computational requirements:** CPU; < 1 s per 512×512 chip
* **Artefact:** none bundled

## Hyperparameters
```json
{
 "tile": 64,
 "ashman_min": 2.0,
 "lee_window": 7,
 "enl": 4.4
}
```

## Validation metrics
```json
{
 "event_holdout_test": {
  "n_chips": 83,
  "abstained_chips": 0,
  "coverage": 1.0,
  "tp": 1933175,
  "fp": 4145705,
  "fn": 368338,
  "tn": 11329631,
  "iou": 0.2998463833548051,
  "precision": 0.3180149961835075,
  "recall": 0.8399583230683467,
  "far": 0.6819850038164925,
  "area_error_km2": 339.57096439403796,
  "reference_area_km2": 208.88222166730904,
  "f1": 0.4613566452074503,
  "iou_95ci_chip_bootstrap": [
   0.22112931278846037,
   0.3849502354285624
  ]
 },
 "event_holdout_validation": {
  "n_chips": 106,
  "abstained_chips": 3,
  "coverage": 0.9724770642201835,
  "tp": 2158685,
  "fp": 4865180,
  "fn": 365530,
  "tn": 18894190,
  "iou": 0.29213284714107174,
  "precision": 0.3073357759581085,
  "recall": 0.8551906236196204,
  "far": 0.6926642240418914,
  "area_error_km2": 425.2064429673951,
  "reference_area_km2": 238.8422347776942,
  "f1": 0.45217153605751104,
  "iou_95ci_chip_bootstrap": [
   0.2100421360175606,
   0.38627059201731084
  ]
 },
 "sen1floods11_sample_chip": {
  "iou": 0.5826019650191633,
  "f1": 0.7362583617316673,
  "precision": 0.8225724005428939,
  "recall": 0.6663382594417078,
  "far": 0.1774275994571061
 },
 "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"
}
```

## Known limitations
* Open water only; flooded vegetation and urban flooding are frequently missed.
* Smooth dry surfaces and radar shadow can appear as water without a pre-event image.
* Sen1Floods11 event holdout (test: Bolivia, India; run 20261203T033734Z): test IoU 0.30 (95 % CI 0.22–0.38) with water area over-estimated ~2.6×; on 512×512 chips the tile selection often finds no water/land contrast and the threshold rises into land backscatter. Worst full-coverage method evaluated; not yet re-tested on whole Sentinel-1 RTC scenes, which is how the API uses it.

## References
* Otsu (1979)
* Lee (1980)
* Martinis et al. (2009)
* Chini et al. (2017)
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211

## Evidence
* `experiments/runs/20261203T033728Z_fld001_sample`
* `experiments/runs/20261203T033734Z_fld001_full`
