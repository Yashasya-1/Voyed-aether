# AETHER-DRT-001 — Drought Intelligence

Code: `engines/aether_engines/earth_ai/drought.py`; job `drought`.

| Index | Method | Data in the job | Requirement (abstains otherwise) |
|---|---|---|---|
| SPI-k | gamma fit per calendar month (MLE, location 0), mixed distribution for zeros, Φ⁻¹ | NASA POWER daily precipitation 1981 → last full month, aggregated to months (months with < 25 valid days are missing) | ≥ 30 reference years (1991–2020 default) |
| SPEI-k | climatic water balance P − PET; three-parameter log-logistic by unbiased PWMs; Φ⁻¹ | as above + Tmin/Tmax for Hargreaves PET (FAO-56 extraterrestrial radiation) | ≥ 30 years; β > 1 in the fit |
| VCI / TCI / VHI | Kogan (1995) | **not wired** — needs MODIS/VIIRS NDVI and LST time series (Earthdata access) | ≥ 10 reference years |

Drought type follows the accumulation scale (WMO 2012): 1–2 months meteorological, 3–6 agricultural, ≥ 7 hydrological; VCI/VHI agricultural. Categories (McKee et al. 1993): moderate ≤ −1.0, severe ≤ −1.5, extreme ≤ −2.0.

Verification: SPI on 45 years of synthetic gamma precipitation with 5 % zeros has mean ≈ 0 and SD ≈ 1; SPEI likewise; the FAO-56 Example 8 extraterrestrial radiation (20° S, 3 Sept) is reproduced (32.2 MJ m⁻² d⁻¹). Abstention below 30 years is tested.

Limitations: gridded precipitation is not gauge data; SPEI depends on the PET method; hydrological drought from surface-water change is not implemented. Agricultural asset exposure is reported only as a stored drought event at the point when SPI ≤ −1.
