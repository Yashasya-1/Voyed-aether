# AETHER-FLD-002 — Flood Susceptibility and Forecast Context

Code: `engines/aether_engines/earth_ai/hydrology.py`; jobs `flood_susceptibility`, `river_discharge`.

## Five things kept apart

| Category | What it is | Phase 4 implementation | Can it be called a forecast? |
|---|---|---|---|
| Observed inundation | satellite-detected water | FLD-001 | no — an observation |
| Static susceptibility | time-invariant terrain screening | HAND/TWI classes | **no** |
| Forecast hazard context | external hydrological / NWP forecasts | GloFAS discharge vs its own climatology; precipitation via ATM-001 | it is the *external model's* forecast; Voyed adds no probability |
| Hydrological simulation | rainfall–runoff / hydraulic modelling | **not implemented** | — |
| Infrastructure exposure | asset ∩ hazard | `hazard_exposure` | depends on the hazard input |

Every output carries `category` and the UI labels it; the susceptibility result says "not a forecast" explicitly.

## Static susceptibility (HAND screening)

Copernicus DEM GLO-30 (≤ 0.05 deg², ≤ 1 M cells) → priority-flood fill with ε → D8 receivers → flow accumulation in elevation order → streams where accumulation ≥ threshold (default 1 km²) → HAND = elevation − elevation of the drainage cell reached downstream (original DEM values) → TWI. Screening classes: high (HAND ≤ 5 m), moderate (5–15 m), low (> 15 m). The class breaks are screening conventions (the 15 m value matches the HAND exclusion of Twele et al. 2016) and are **not calibrated** against observed floods.

Tests: synthetic V-valley (stream along the valley floor; HAND = 0 on the stream and increasing away from it; pit filled); accumulation bounded by the cell count. Runtime: 1 M cells in 5.8 s on 2 vCPU.

## River discharge context (GloFAS)

Ensemble (51 members) daily discharge for 30 days at the nearest GloFAS river pixel, compared with the GloFAS reanalysis climatology at the same pixel (1984–present, ≥ 10 years required, else abstain). Reported per day: ensemble median, its percentile within the model climate, and the fraction of members above the climate's 95th/99th percentiles — labelled "uncalibrated ensemble relative frequency — not a probability".

## Not implemented (and why)

* Statistical/ML susceptibility models (LR/RF/GB): no validated Indian flood inventory was reachable to train and test them; training on unvalidated labels would produce untestable maps.
* Forecast flood probabilities: no calibration data (observed flood occurrence vs forecasts) exist in the project.
* Catchment delineation is available implicitly via D8 receivers but not exposed as a product yet.
