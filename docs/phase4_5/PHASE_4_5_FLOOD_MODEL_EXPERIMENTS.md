# Phase 4.5 — Flood Model Experiments

## Design (pre-registered)

The promotion criteria (`PHASE_4_5_MODEL_PROMOTION_CRITERIA.md`, commit `c015add`) were committed **before** any Phase 4.5 flood experiment was run. The experiment is `scripts/experiments/fld001_v2.py`:

| Stage | Content |
|---|---|
| reproduce | Re-run of the Phase 4 GRD experiment (C1) |
| fetch | The same acquisitions from Planetary Computer RTC, matched by date (±1 day) and relative orbit, onto each chip's grid. Copernicus DEM and WorldCover are fetched for failure analysis. |
| shift | Per-chip GRD↔RTC backscatter differences |
| select | Algorithm × feature set chosen on the **validation** events only. Algorithms: logistic, random forest, hist-gradient-boosting, gradient boosting. Feature sets: base, +JRC permanent water, +terrain (`elev_rel_m`, slope), all. |
| loeo | Leave-one-event-out over all 11 events, for the candidate and the baselines |
| holdout | The original split (test: Bolivia, India) |
| promotion | C1–C8 evaluated mechanically into `promotion.json` |

The decision threshold is fixed at probability 0.5. Chip-local relative elevation is named `elev_rel_m`, not HAND, because a 512 × 512 chip has no catchment context.

## Results available

**Phase 4 GRD domain, executed twice on GitHub Actions with identical results** (`experiments/runs/20261203T033734Z_fld001_full`, `…050717Z_fld001_full`):

| Method (test events Bolivia + India) | Coverage | IoU [95 % CI] | Area vs reference |
|---|---|---|---|
| Logistic regression | 100 % | **0.566** [0.482–0.634] | +5 % |
| Random forest | 100 % | 0.539 [0.457–0.608] | +23 % |
| Gradient boosting | 100 % | 0.540 [0.459–0.609] | +22 % |
| Split-based Otsu, Lee VH (**API default**) | 100 % | **0.300** [0.221–0.385] | **+163 %** |
| Otsu, unfiltered VH | 17 % (abstains elsewhere) | 0.739 on its 14 chips; logistic 0.802 on the same chips | +14 % |

The full tables and figures are in `docs/phase4/PHASE_4_EVENT_HOLDOUT_RESULTS.md` and `docs/phase4/figures/`.

## Phase 4.5 run (`experiments/runs/20261203T164249Z_fld001_v2`, 3 Dec 2026, 39 min, peak 811 MB)

### C1: reproduction

The logistic model's test IoU was **0.5658**. That is identical (to every digit) to the two Phase 4 runs.

### Model selection (validation events Paraguay and Sri Lanka only)

| | base | + JRC | + terrain | all |
|---|---|---|---|---|
| Logistic | 0.526 | 0.527 | 0.545 | **0.546** |
| Random forest | 0.492 | 0.494 | 0.489 | 0.484 |
| Hist-gradient boosting | 0.493 | 0.494 | 0.475 | 0.475 |
| Gradient boosting | 0.498 | 0.500 | 0.474 | 0.474 |

Baselines on validation: global Otsu 0.455 (abstains on 50 % of chips), split-based Otsu (API default) 0.292, fixed threshold −18.25 dB 0.389. The selected candidate is **logistic, all features** (VV, VH, Lee-filtered, JRC occurrence, relative elevation, slope). The tree ensembles did not beat a linear model.

### Leave-one-event-out over all 11 events (GRD domain), IoU

| Event | Candidate | Logistic (base) | Split-based Otsu (API) | Fixed threshold | Global Otsu* |
|---|---|---|---|---|---|
| Bolivia | 0.70 | 0.70 | 0.56 | 0.65 | 0.70 |
| Ghana | 0.58 | 0.55 | 0.15 | 0.48 | 0.56 |
| India | 0.52 | 0.53 | 0.27 | 0.49 | 0.48 |
| Mekong | 0.82 | 0.83 | 0.65 | 0.78 | 0.72 |
| Nigeria | 0.75 | 0.71 | 0.36 | 0.64 | 0.58 |
| Pakistan | 0.17 | 0.15 | 0.15 | 0.13 | 0.22 |
| Paraguay | 0.48 | 0.44 | 0.27 | 0.27 | 0.44 |
| Somalia | 0.14 | 0.14 | 0.11 | 0.11 | 0.13 |
| Spain | 0.52 | 0.47 | 0.34 | 0.34 | 0.76 |
| Sri Lanka | 0.55 | 0.56 | 0.32 | 0.44 | 0.48 |
| USA | 0.27 | 0.24 | 0.12 | 0.12 | 0.60 |
| **Pooled** | **0.468** | 0.444 | **0.266** | 0.320 | 0.516* |
| Area mapped / reference | 1.63 | 1.67 | 2.64 | 2.52 | 1.34* |

\*Global Otsu answers on only 39 % of chips (175 of 446) and abstains elsewhere. Its scores cover only the easy chips.

* The candidate beats the API baseline in **11 of 11 events**: mean +0.20 IoU, event-bootstrap 95 % interval **[+0.13, +0.28]**. Its worst event (Somalia, 0.14) is no worse than the baseline's worst.
* All full-coverage methods **over-map water**. The candidate maps 1.6× the reference area; the API baseline maps 2.6×.
* The tree-cover and cropland/built-up classes are weak (IoU 0.32, 0.08 and 0.02 respectively). Radar water mapping in vegetation and towns is a known limitation.
* Holdout test (Bolivia + India): candidate 0.554 (area 1.19); API baseline 0.303 (area 2.60); fixed threshold 0.519.
* Compute: 0.04 s for 512², 0.22 s for 1024², negligible extra memory.

### RTC domain (the API's input)

This stage **failed before evaluating anything**: 0 of 446 chips were retrieved. The Sen1Floods11 metadata writes dates as `2018/02/15`, and the script parsed only `2018-02-15`. The parsing is now fixed. **No RTC number exists yet**, and a re-run with suite `phase45` is needed.

## Still missing

Everything in the RTC domain: LOEO, holdout and the promotion criteria C2–C8. **No RTC-domain number is reported or estimated.**

To execute: push the repository, open Actions → *Scientific demonstrations (live data)* → Run workflow → suite `phase45`. Then download the artifact and commit `experiments/runs/*_fld001_v2*`.
