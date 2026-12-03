# AETHER-PRD-001 — Probabilistic Forecasting Framework

Code: `engines/aether_engines/earth_ai/forecasting.py`, `metrics.py`; tables `forecast_records`, `forecast_uncertainty`.

## Forecast record (enforced in code and in the database)

Issue time, valid time, lead time (computed — a database generated column), coverage geometry, variable, unit, model id and version, input sources, value, uncertainty, status (`issued` / `abstained`), abstention reasons, limitations. Constraints: valid time ≥ issue time; an abstained forecast has no value and at least one reason; a `calibrated_probability` requires a calibration id; a deterministic (`none`) record cannot carry a probability.

## Uncertainty types

`none` · `ensemble_quantiles` · `prediction_interval` · `calibrated_probability` · `uncalibrated_ensemble_frequency` (labelled "not a probability") · `sensitivity_range`.

## Abstention

Required input missing; input older than the age limit; input outside the validated range; model disagreement above tolerance (e.g. GFS vs ECMWF spread); calibration not established (n < 200 evaluation cases or ECE > 0.05); EVT record shorter than 20 years.

## Calibration

Isotonic regression fitted on one period and evaluated on a later one; reliability bins, ECE, Brier and Brier skill score are stored in the calibration record; `probability_or_abstain` issues a probability only for a usable record. No real calibration record exists in Phase 4, so the platform issues **no probabilities**.

## Ensembles and extremes

Ensemble summary: mean, SD, 10/25/50/75/90 % quantiles and the member fraction beyond a threshold (uncalibrated). GEV: maximum-likelihood fit with bootstrap 95 % intervals; return periods longer than twice the record are flagged as extrapolation; stationarity is assumed and stated.

## Verification metrics (`metrics.py`)

Categorical: POD, FAR (ratio), POFD, CSI/IoU, F1, precision, recall, frequency bias, HSS, area error. Continuous: MAE, RMSE, bias, correlation, generic skill score. Probabilistic: Brier, BSS, reliability/ECE, CRPS (ensemble, fair, Gaussian), pinball loss, interval coverage. Uncertainty of scores: block bootstrap over groups (chips, days, stations) — pixels and hours are never resampled individually. Checked against brute-force CRPS and numerical integration of the Gaussian CRPS.
