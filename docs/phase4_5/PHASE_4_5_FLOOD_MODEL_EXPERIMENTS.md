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

## Results not yet available

The RTC-domain, LOEO and promotion stages need network access to Planetary Computer and the Sen1Floods11 bucket. This build environment cannot reach them. They run in the GitHub workflow "Scientific demonstrations (live data)" with suite `phase45`. That run had **not** been executed and imported when this document was written. **No RTC-domain number is reported here, and none has been estimated.**

To execute: push the repository, open Actions → *Scientific demonstrations (live data)* → Run workflow → suite `phase45`. Then download the artifact and commit `experiments/runs/*_fld001_v2*`.
