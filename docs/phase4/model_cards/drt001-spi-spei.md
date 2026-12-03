# Model card — SPI and SPEI drought indices

* **Identifier / version:** `drt001-spi-spei` / `0.1.0`
* **Engine:** AETHER-DRT-001
* **Status:** **software_tested**
* **Scientific objective:** Standardised precipitation (–evapotranspiration) anomalies
* **Algorithm:** gamma (SPI, mixed zero) / log-logistic PWM (SPEI), Hargreaves PET; ≥ 30-year reference
* **Training dataset:** none (algorithmic, no trained parameters)
* **Training date:** —
* **Geographic validation scope:** not validated
* **Temporal validation scope:** not validated
* **Computational requirements:** CPU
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
* Gridded precipitation products differ; results depend on the reference period.

## References
* McKee et al. (1993)
* Vicente-Serrano et al. (2010)
* Hargreaves & Samani (1985)
* WMO (2012) SPI User Guide

## Evidence
* none recorded
