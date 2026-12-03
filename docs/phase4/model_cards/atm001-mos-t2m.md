# Model card — 2 m temperature post-processing (bias correction, linear MOS, GBM MOS, quantile GBM)

* **Identifier / version:** `atm001-mos-t2m` / `0.1.0`
* **Engine:** AETHER-ATM-001
* **Status:** **blocked**
* **Scientific objective:** Station-level correction of NWP 2 m temperature by lead day
* **Algorithm:** OLS / HistGradientBoosting (squared + pinball loss)
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU; < 1 min per lead bucket
* **Artefact:** none bundled

## Hyperparameters
```json
{}
```

## Validation metrics
```json
{}
```

## Known limitations
* Archived forecasts and station observations not reachable from the build environment; experiment runs in GitHub Actions.

## References
* Glahn & Lowry (1972) MOS
* Wilks (2019)

## Evidence
* none recorded
