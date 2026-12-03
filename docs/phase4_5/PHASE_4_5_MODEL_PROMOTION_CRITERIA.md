# Phase 4.5 — Pre-registered FLD-001 Model Promotion Criteria

**Status: PRE-REGISTERED.** These criteria were written and committed **before** any Phase 4.5 flood experiment was run, including the RTC-domain and leave-one-event-out experiments. The git commit that adds this file is the timestamp. If the criteria change after results are seen, every change is listed under "Amendments" with its reason, and the original wording is kept.

## What a "candidate" is

* **Candidate:** one FLD-001 learned model, i.e. an algorithm plus a feature set, a hyperparameter setting and a preprocessing input schema.
* **How it is chosen:** only on the **validation events** (Paraguay, Sri-Lanka) of the original Sen1Floods11 split, after training on the 7 training events. The test events (Bolivia, India) and the leave-one-event-out (LOEO) results are never used to choose the algorithm, features, hyperparameters or decision threshold.
* **Decision threshold:** fixed at probability 0.5. It is not tuned.
* **Operational baseline:** split-based Otsu on Lee-filtered VH (`fld001-sar-splitbased-otsu-vh`), the method the API runs today.

## Promotion requires ALL of the following

| # | Criterion | Measured on |
|---|---|---|
| C1 | **Reproduction.** The Phase 4 logistic-regression test IoU (0.566) is reproduced within ±0.01 on the original split in the GRD domain. | `fld001_v2` reproduce stage |
| C2 | **Operational domain.** The candidate is trained and evaluated on Planetary Computer `sentinel-1-rtc` γ° inputs (`s1-rtc-pc-gamma0-linear/1`), the product the API reads. Each RTC acquisition is matched to its Sen1Floods11 chip by date (±1 day) and relative orbit. At least 80 % of the 446 chips must be retrievable with ≥ 90 % valid pixels. | `fld001_v2 --domain rtc` |
| C3 | **Beats the operational baseline.** Pooled LOEO IoU of candidate > baseline, both in the RTC domain, and the 95 % event-bootstrap interval of the per-event IoU difference lies entirely above 0. | LOEO, 11 folds |
| C4 | **Generalises across events.** The candidate's IoU ≥ the baseline's IoU in at least 8 of 11 LOEO events, and its worst-event IoU ≥ the baseline's worst-event IoU. | LOEO per event |
| C5 | **Area bias.** Pooled LOEO ratio of predicted to reference water area is within [0.75, 1.33]. | LOEO |
| C6 | **Original held-out events.** On the test events (Bolivia, India), RTC domain: candidate IoU ≥ baseline IoU + 0.10. | original split |
| C7 | **Compute.** On a GitHub-hosted runner, CPU inference is ≤ 2 s per 512 × 512 window, and peak extra memory on a 1024 × 1024 window is ≤ 150 MB. | benchmark stage |
| C8 | **Provenance and safety.** The artefact is JSON or skops with a registered SHA-256; it declares `input_schema` (preprocessing version, accepted sources, bands, max pixel spacing); `check_compatibility` passes on the operational input descriptor. | registry + unit tests |

The aspirational IoU of 0.65 is **not** a criterion.

## If no candidate passes

The candidate stays `experimental` or `scientifically_evaluated`, and the reasons are documented. The API keeps its current method.

The *baseline itself* may be replaced only by another non-learned method (e.g. global Otsu with abstention) that meets C2–C6 against the current baseline. In that case the API must report where it abstains.

## Activation

Activation is a database record (`model_deployments`), set by a super-admin through a function that refuses activation unless a promotion decision references passing evidence. The previous active model is kept, and rollback is one function call. Every stored result records the model version that produced it.

## Not criteria (reported only)

* Flood-only IoU: water in the label minus JRC permanent water.
* Per-land-cover results.
* Precision, recall, F1, false-positive rate (FPR), false-negative rate (FNR), critical success index (CSI).

These are reported so that failure modes stay visible. They are not tuned against.

## Amendments

None.
