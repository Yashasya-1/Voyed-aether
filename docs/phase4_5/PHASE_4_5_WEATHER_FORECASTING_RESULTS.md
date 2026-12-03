# Phase 4.5 — Weather Forecasting Results (ATM-001 post-processing)

**Status: results pending.** The experiment has not executed successfully on real data. **No skill number exists**, and none is reported or estimated here.

## What will be measured

For each variable (2 m temperature, 10 m wind, 2 m RH, 6-h precipitation), lead day and method, the run produces:

* **Methods compared:** raw NWP, persistence, station climatology, mean bias correction, linear, ridge, random-forest and gradient-boosting MOS, and a gradient-boosting quantile interval (10–90 %).
* **Metrics:** MAE, RMSE, bias, and skill against raw and against persistence with 95 % day-block bootstrap intervals; extremes (above the station's training 95th percentile); per-station results; results at unseen stations.
* **Rule:** skill is claimed for a lead bucket **only** if validation shows a significant improvement over **both** raw NWP and persistence. The test period is reported once.
* **Figures:** forecast-error by lead, reliability of the quantile interval.

## Software verification (not skill)

The pipeline runs end to end offline on synthetic data with a known bias (engines tests). One bug that would have hidden results was found and fixed: the unseen-station comparison was always empty (engineering log, item 9).

## Consequence for the product

ATM-001 in production shows **raw model output with indicators**, labelled as forecast. No post-processed forecast is issued. The capability matrix marks ATM-001 "Evaluation pending".

## To complete

Run the workflow with suite `phase45`, then import `experiments/runs/*_atm001_postprocessing` and regenerate this document from its `metrics.json`.
