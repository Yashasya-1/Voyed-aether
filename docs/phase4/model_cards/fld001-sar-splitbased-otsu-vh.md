# Model card — SAR water — split-based Otsu on Lee-filtered VH

* **Identifier / version:** `fld001-sar-splitbased-otsu-vh` / `0.1.0`
* **Engine:** AETHER-FLD-001
* **Status:** **software_tested**
* **Scientific objective:** Open surface-water mapping from Sentinel-1 VH backscatter
* **Algorithm:** Lee 7×7 → bimodal tiles (GMM Ashman D > 2) → Otsu threshold
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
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
 "sen1floods11_sample_chip": {
  "iou": 0.5826019650191633,
  "f1": 0.7362583617316673,
  "precision": 0.8225724005428939,
  "recall": 0.6663382594417078,
  "far": 0.1774275994571061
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
* Martinis et al. (2009)
* Chini et al. (2017)
* Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211

## Evidence
* `experiments/runs/20261203T021409Z_fld001_sample`
