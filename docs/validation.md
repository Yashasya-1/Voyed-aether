# Scientific validation strategy

> **Phase 2 update:** see [phase2/PHASE_2_SCIENTIFIC_VALIDATION.md](phase2/PHASE_2_SCIENTIFIC_VALIDATION.md) — real-data demonstrations pending.

Software that runs is not evidence that it is accurate. Each engine moves to `validated` only after
the evaluation below is run, recorded in `model_evaluations`, and reviewed.

| Engine | Status | Validation | Baseline | Metrics |
|---|---|---|---|---|
| Kp → G-scale | experimental | Threshold unit tests vs. NOAA scale (done) | — (deterministic mapping) | Exact agreement |
| SGP4 propagation | experimental | Consistency tests (done). Planned: compare against CelesTrak SupGP / precision ephemerides for ISS and GNSS over 1–7 days from epoch | Published SGP4 error growth | Position RMSE vs. time from epoch |
| Atmospheric hazard | planned | Hindcast 2 years for selected regions | Persistence, climatology, GFS raw | MAE, RMSE, skill score, POD/FAR for thresholds |
| SAR flood extent | planned | Against reference flood maps (e.g. Copernicus EMS) | Otsu threshold | IoU, precision, recall, F1 |
| Wildfire proximity | planned | Against FIRMS + burned-area products | Distance rule | Precision, recall, PR-AUC |
| Drag estimate | planned | Against observed decay of selected LEO objects | Constant-density model | Along-track error, decay-time error |
| Risk engine | planned | Historical incident backtest per asset class | Hazard-only rule | Brier (if probabilistic), F1, false-alarm ratio, calibration |

## Reproducibility
Dataset versions and checksums (`scientific_datasets`), model versions and configuration
(`model_versions`), experiment logs, automated tests in CI, historical backtests, and provenance on every
stored value.
