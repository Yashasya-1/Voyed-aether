# Phase 4 — Experimental Methodology

Framework: `engines/aether_engines/earth_ai/experiments.py`. Scripts: `scripts/experiments/fld001_sen1floods11.py`, `scripts/experiments/atm001_postprocessing.py`. Runs: `experiments/runs/<UTC>_<name>/`.

## What every run stores

`config.json` (all parameters, seed, dataset identifiers), `hardware.json` (CPU model, logical CPUs, RAM, OS, Python and library versions, GPU = none), `log.txt` (timestamped stages), `metrics.json` (results, dataset version, split, model card), `resources.json` (wall time, CPU time, peak RSS per stage), `plots/`, `models/` (JSON / skops only), `dataset_card.md`. Seeds are fixed (`set_seeds`, `random_state` on every estimator). No paid tracking service is used.

## Protocols

**FLD-001 (Sen1Floods11).** Event holdout (validation: Paraguay, Sri-Lanka; test: Bolivia, India); training pixels: ≤ 1,000 per class per chip from training events; threshold methods need no training and are scored on every chip; ML models are fitted once; the model with the best pooled validation IoU is "selected"; test metrics are pooled over all test-event pixels, with 95 % intervals by bootstrapping whole chips; per-event metrics are reported for all events (training events flagged as optimistic for ML). Sample mode: whole-chip evaluation of threshold/optical methods; ML only on spatial blocks of the same scene with an 8-pixel buffer, explicitly labelled not independent.

**ATM-001.** Forecasts available at issue time only (archived runs by lead day); persistence uses the observation N days before valid time; time-ordered splits with 3-day embargo; unseen-station test; support rule (validation bootstrap vs raw and persistence); test reported once.

## Ablation, feature importance, error analysis

* Ablation in the sample run: speckle filter off → abstention (no bimodality); VV vs VH; Otsu vs KI; global vs split-based.
* Error analysis: confusion matrices; hit/false-alarm/miss map; histogram of backscatter by reference class (`fld001_sample_histogram.png`) shows the overlap that limits any single threshold.
* Feature importance for tree models is available from the saved artefacts once the full experiment runs (not meaningful on one chip).

## Resource measurement

`resources.json` per stage plus `peak_rss_mb` overall; see PHASE_4_RESOURCE_CONSUMPTION.md.

## Reproduce

```bash
pip install -r services/api/requirements-dev.txt && pip install -e "engines[geo,ml,experiments]"
python scripts/experiments/fld001_sen1floods11.py --mode sample            # works offline-ish (GitHub raw)
python scripts/experiments/fld001_sen1floods11.py --mode full              # needs storage.googleapis.com
python scripts/experiments/atm001_postprocessing.py                        # needs Open-Meteo + NOAA NCEI
python scripts/build_phase4_catalogue.py && python scripts/build_phase4_cards.py
```
