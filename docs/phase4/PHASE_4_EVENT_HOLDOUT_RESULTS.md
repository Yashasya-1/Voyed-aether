# Phase 4 — FLD-001 Sen1Floods11 Event-Holdout Results

**Run:** `experiments/runs/20261203T033734Z_fld001_full`. It was executed by GitHub Actions ("Scientific demonstrations (live data)") on 3 Dec 2026, on a 4-vCPU Intel Xeon with 15 GB RAM and no GPU. The run took 14 min in total, with a peak memory of 451 MB.
**Data:** 446 Sentinel-1 chips from Sen1Floods11 v1.1 with hand-made labels (`gs://sen1floods11`, MD5-verified; 892 files, 732 MB; CC BY 4.0). The dataset is cited as Bonafilia et al. (2020).
**Protocol:**
* Whole flood events are held out from training. The training events are Ghana, Mekong, Nigeria, Pakistan, Somalia, Spain and the USA; Paraguay and Sri-Lanka are used for validation (model selection), and Bolivia and India for the test.
* The machine-learning models were trained on 444,490 pixels drawn from the training events only.
* Results pool the confusion counts of all chips that each method mapped. The 95 % intervals come from a chip-level bootstrap (500 resamples).
* The test events were scored once.
* "Coverage" is the share of chips for which a method produced a map at all. Threshold methods abstain when the backscatter histogram is not bimodal.

All tables below are generated from `reanalysis.json` in the run folder. The original `metrics.json` is left unchanged.

**Reproduced.** A second GitHub Actions run with the corrected code (`experiments/runs/20261203T050717Z_fld001_full`, same dataset version `0300ea7f239fbc12`, seed 42) selected logistic regression from validation data and reproduced every method's test IoU, coverage and bootstrap interval exactly.

**Validation events ['Paraguay', 'Sri-Lanka']**

| Method | Coverage (chips mapped) | IoU [95 % CI] | F1 | Precision | Recall | Mapped area vs reference |
|---|---|---|---|---|---|---|
| Otsu, unfiltered VH | 20% (22/109) | 0.678 [0.562–0.792] | 0.808 | 0.733 | 0.899 | +22.4 km² on 98.4 km² (+23%) |
| Otsu, Lee VH | 50% (54/109) | 0.455 [0.343–0.573] | 0.625 | 0.489 | 0.866 | +145.3 km² on 188.4 km² (+77%) |
| Kittler–Illingworth, Lee VH | 50% (54/109) | 0.440 [0.304–0.595] | 0.611 | 0.538 | 0.706 | +62.9 km² on 188.4 km² (+33%) |
| Otsu, Lee VV | 26% (28/109) | 0.537 [0.378–0.726] | 0.699 | 0.594 | 0.849 | +40.7 km² on 94.6 km² (+43%) |
| Split-based Otsu, Lee VH (API default) | 97% (106/109) | 0.292 [0.210–0.386] | 0.452 | 0.307 | 0.855 | +425.2 km² on 238.8 km² (+178%) |
| Logistic regression | 99% (108/109) | 0.526 [0.409–0.624] | 0.690 | 0.605 | 0.801 | +75.8 km² on 238.8 km² (+32%) |
| Random forest | 99% (108/109) | 0.489 [0.376–0.582] | 0.657 | 0.529 | 0.868 | +150.3 km² on 238.8 km² (+63%) |
| Gradient boosting | 99% (108/109) | 0.490 [0.377–0.582] | 0.658 | 0.528 | 0.872 | +153.0 km² on 238.8 km² (+64%) |

**Test events ['Bolivia', 'India']**

| Method | Coverage (chips mapped) | IoU [95 % CI] | F1 | Precision | Recall | Mapped area vs reference |
|---|---|---|---|---|---|---|
| Otsu, unfiltered VH | 17% (14/83) | 0.739 [0.624–0.813] | 0.850 | 0.796 | 0.911 | +14.8 km² on 105.0 km² (+14%) |
| Otsu, Lee VH | 40% (33/83) | 0.533 [0.392–0.671] | 0.695 | 0.574 | 0.881 | +81.5 km² on 155.0 km² (+53%) |
| Kittler–Illingworth, Lee VH | 40% (33/83) | 0.418 [0.260–0.577] | 0.590 | 0.464 | 0.808 | +113.5 km² on 155.0 km² (+73%) |
| Otsu, Lee VV | 33% (27/83) | 0.566 [0.395–0.714] | 0.723 | 0.636 | 0.837 | +43.2 km² on 139.7 km² (+31%) |
| Split-based Otsu, Lee VH (API default) | 100% (83/83) | 0.300 [0.221–0.385] | 0.461 | 0.318 | 0.840 | +339.6 km² on 208.9 km² (+163%) |
| Logistic regression | 100% (83/83) | 0.566 [0.482–0.634] | 0.723 | 0.706 | 0.740 | +10.1 km² on 208.9 km² (+5%) |
| Random forest | 100% (83/83) | 0.539 [0.457–0.608] | 0.700 | 0.635 | 0.780 | +47.3 km² on 208.9 km² (+23%) |
| Gradient boosting | 100% (83/83) | 0.540 [0.459–0.609] | 0.701 | 0.638 | 0.778 | +45.7 km² on 208.9 km² (+22%) |

**Abstaining methods vs logistic regression on the same chips**

| Method | Split | Chips | IoU (method) | IoU (logistic, same chips) |
|---|---|---|---|---|
| Otsu, unfiltered VH | validation | 22 | 0.678 | 0.723 |
| Otsu, unfiltered VH | test | 14 | 0.739 | 0.802 |
| Otsu, Lee VH | validation | 54 | 0.455 | 0.544 |
| Otsu, Lee VH | test | 33 | 0.533 | 0.677 |
| Kittler–Illingworth, Lee VH | validation | 54 | 0.440 | 0.544 |
| Kittler–Illingworth, Lee VH | test | 33 | 0.418 | 0.677 |
| Otsu, Lee VV | validation | 28 | 0.537 | 0.638 |
| Otsu, Lee VV | test | 27 | 0.566 | 0.720 |

**Per-event IoU (logistic regression; train events are optimistic)**

| Event | Role | Chips | IoU |
|---|---|---|---|
| Bolivia | test | 15 | 0.706 |
| India | test | 68 | 0.535 |
| Paraguay | validation | 66 | 0.477 |
| Sri-Lanka | validation | 42 | 0.595 |

![Test IoU by method, with coverage](figures/fld001_event_holdout_test_iou.png)

![Per-event IoU](figures/fld001_event_holdout_per_event_iou.png)

## Findings

1. **Logistic regression is the best method that maps every chip.** On the test events it reached IoU 0.566 (95 % CI 0.48–0.63) and F1 0.72, and its total mapped water area was within 5 % of the reference. This is modest skill: roughly one water pixel in four is missed, and 29 % of the pixels it mapped as water were not water in the reference.
2. **More complex models did not help.** The random forest and gradient boosting both scored 0.54 on the test events, with intervals that overlap logistic regression's. On the validation events they were also lower (0.49 vs 0.53).
3. **The split-based Otsu method used by the API by default performed worst.** It scored IoU 0.30 on the test events and mapped 2.6 times the reference water area. Its high recall (0.84) and low precision (0.32) show the threshold set too high, so land is classified as water. One explanation: a 512 × 512 chip holds only 64 tiles, and in many chips no tile has a clear water/land contrast. This is a negative result for the API default **on chips**. Whole Sentinel-1 scenes, which is how the API uses the method, have not been evaluated.
4. **Global thresholds look good only on the chips where they do not abstain.**
   * Otsu on unfiltered VH abstained on 83 % of test chips. On the remaining 17 % (14 chips, clearly bimodal) it scored 0.739.
   * Logistic regression scored 0.802 on the same 14 chips.
   * On every set of chips where a threshold method produced a map, logistic regression was better, by 0.04–0.26 IoU.
5. **Results differ by event.** Logistic regression IoU ranges from 0.48 (Paraguay) to 0.71 (Bolivia). Most test chips come from India (68 of 83), so the pooled test score is mostly an India result.

## Correction to the original selection rule

The experiment as first run chose its default method by "highest pooled validation IoU". That rule picked unfiltered-VH Otsu, because that method was scored only on the 20 % of chips it did not abstain on, which are easy ones. The rule now accepts a method as default only if it maps at least 90 % of validation chips (`MIN_COVERAGE`), and abstaining methods are compared with the default on exactly the chips they scored.

The corrected rule picks logistic regression using validation data only:
* Logistic regression 0.526, gradient boosting 0.490, random forest 0.489, split-based Otsu 0.292.
* Under either rule, logistic regression is the best of the methods that map every chip.

The fault was noticed from the coverage column, not from test scores. Because the test results had already been seen, this correction is disclosed here, and the original selection is kept in `metrics.json`. To reproduce: `python scripts/experiments/fld001_sen1floods11.py --resummarise experiments/runs/20261203T033734Z_fld001_full` (needs no data download).

## Limits of this evidence

* Sen1Floods11 labels include permanent water, so flood-only skill is not measured.
* Only 11 events were used, and the test score is dominated by one event (India, 68 of 83 chips).
* The chips are Sentinel-1 GRD σ° in dB. The API reads Planetary Computer RTC γ°. The trained logistic model (`engines/aether_engines/earth_ai/models/artefacts/fld001_logistic.json`, SHA-256 `f8f84bbb…`) is registered with this card but is **not** wired into the API until that domain shift is checked.
* The labels come from Sentinel-2 imagery, up to a few days apart from the Sentinel-1 acquisition.
