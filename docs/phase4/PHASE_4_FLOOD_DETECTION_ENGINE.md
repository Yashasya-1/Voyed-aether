# AETHER-FLD-001 — Satellite Flood Detection

Code: `engines/aether_engines/earth_ai/flood.py`; job `flood_detection` (`services/api/app/earth_ai_service.py`); experiment `scripts/experiments/fld001_sen1floods11.py`.

## Pipeline (operational job)

1. **Scene search** — Sentinel-1 RTC (Planetary Computer) in the post-event window [event date, +1–12 days]; a pre-event scene from the **same relative orbit** in [−6…48 days, −1 day].
2. **Read** — windowed COG read of the AOI (≤ 0.1 deg²). If the window exceeds 4 M pixels it is read at reduced resolution and the effective resolution is reported.
3. **Calibration** — RTC gamma0 is radiometrically terrain-corrected (Catalyst processing); converted to dB.
4. **Speckle filter** — Lee 7×7 (ENL 4.4).
5. **Exclusions** — no data; HAND > 15 m when a HAND raster is supplied; radar shadow/layover when a mask is supplied (RTC on Planetary Computer ships no layover mask — reported as a limitation).
6. **Threshold** — split-based tile selection: 64-px tiles whose values fit a two-component Gaussian mixture with Ashman's D > 2 and a minority class ≥ 10 %; one Otsu (or Kittler–Illingworth) threshold from the pooled tiles. **Abstention** if no bimodal evidence exists.
7. **Change detection / permanent water** — with a pre-event scene: flood = water now ∧ Δσ° ≤ −3 dB ∧ not water before; permanent = water in both. Without a pre-event scene: JRC GSW occurrence ≥ 75 % (configurable) is permanent and other water is "flood". With neither: class "surface water (permanence unknown)" and the hazard is stored as `surface_water`, not `flood`.
8. **Outputs** — class raster (GeoTIFF + PNG), polygons (8-connected, minimum mapping unit), geodesic areas per class, observation time, method, threshold, bimodality, exclusion counts, threshold sensitivity (pixels at threshold ± 1 dB), provenance (scene IDs, orbit), limitations, explanation, and exposure of the organisation's assets.

Classes: 0 not water · 1 flood (new water) · 2 permanent/reference water · 3 surface water (permanence unknown) · 255 excluded/no data.

## Uncertainty

Threshold methods have no calibrated probability. The engine reports the change in water area for a ±1 dB threshold shift and the bimodality statistic. Probabilities from the logistic model will only be shown once it is calibrated on held-out events (Phase 4 has no such record).

## Real-data evaluation (Sen1Floods11 sample chip, Spain, 17 Sept 2019)

Run: `experiments/runs/20261203T021409Z_fld001_sample`. Reference: independent hand label (from Sentinel-2 on 18 Sept 2019). Whole-chip scores for the water class (n = 1 chip, ≈ 0.26 M valid pixels):

| Method | Threshold | IoU | Notes |
|---|---|---|---|
| Otsu, unfiltered VH | −21.46 dB | — | **abstained**: GMM Ashman D = 1.32 (not bimodal) |
| Otsu, Lee VH | −20.93 dB | 0.594 | D = 2.94 |
| Kittler–Illingworth, Lee VH | −22.86 dB | 0.532 | |
| Otsu, Lee VV | −13.37 dB | 0.590 | D = 3.41 |
| **Split-based Otsu, Lee VH (default)** | −21.46 dB | **0.583** | 35 of 64 tiles bimodal; F1 0.736, precision 0.823, recall 0.666, FAR 0.177, area −19 % |
| NDWI (S2 L1C TOA) | 0 | 0.679 | |
| MNDWI (TOA) | 0 | 0.615 | |
| AWEInsh (TOA) | 0 | **0.717** | |
| AWEIsh (TOA) | 0 | 0.712 | |

Interpretation: the SAR methods under-detect water (recall 0.67) on this chip; optical indices score higher, as expected because the reference labels were drawn from Sentinel-2. Speckle filtering was necessary for any bimodal evidence. One chip cannot support claims about other regions or events.

Figures: `docs/phase4/figures/fld001_sample_comparison.png`, `fld001_sample_histogram.png`, `fld001_sample_iou.png`, `fld001_sample_confusion.png`.

## Machine-learning baselines

Logistic regression, random forest and histogram gradient boosting on 6 SAR features. On the sample chip they can only be trained on spatial blocks of the same scene (IoU on held-out blocks: logistic 0.633, RF 0.624, HGB 0.606 vs Otsu-Lee 0.613 on the same blocks) — **not an independent test**. The independent evaluation (11 events, event holdout, selection on validation events) is implemented and tested offline but needs the GCS bucket (GitHub Actions). U-Net/SegFormer were not implemented: no GPU, and baselines must be established first.

## Limitations

Open water only; flooded vegetation and urban flooding missed; smooth dry surfaces and shadow can be false water without a pre-event image; snapshot at overpass time; areas are planimetric (no depth); Planetary Computer anonymous access can be rate-limited.
