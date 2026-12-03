# Phase 4 — Scientific Literature Review

Method selection followed one rule: establish physically or statistically grounded baselines first, add machine learning only where labelled data and compute exist, and never claim novelty — every method below is published prior work. References are given in author–year form; all were cited from the published literature and the cited software sources, none were invented.

## 1. Satellite flood detection

| Method | Reference | Formulation | Inputs → outputs | Training | Compute | Applicability / limitations | Validation | Commercial / reproducible |
|---|---|---|---|---|---|---|---|---|
| NDWI | McFeeters (1996) *IJRS* 17 | (G − NIR)/(G + NIR) > 0 | S2 B3, B8 → water mask | none | trivial | clouds; turbid water; built-up false positives | IoU vs labels | yes / yes |
| MNDWI | Xu (2006) *IJRS* 27 | (G − SWIR1)/(G + SWIR1) > 0 | B3, B11 | none | trivial | suppresses built-up better than NDWI | as above | yes / yes |
| AWEI (nsh, sh) | Feyisa et al. (2014) *RSE* 140 | 4(G−SWIR1) − (0.25 NIR + 2.75 SWIR2); B + 2.5G − 1.5(NIR+SWIR1) − 0.25 SWIR2 | B2, B3, B8, B11, B12 | none | trivial | calibrated on Landsat surface reflectance | as above | yes / yes |
| SAR thresholding (Otsu) | Otsu (1979) *IEEE SMC* 9 | maximise between-class variance of σ° histogram | S1 VV/VH dB | none | O(N) | requires a bimodal histogram; smooth surfaces/shadow are dark too | IoU | yes / yes |
| Minimum-error threshold | Kittler & Illingworth (1986) *Pattern Recognition* 19 | minimise J(t) for two Gaussian classes | as above | none | O(N) | same | IoU | yes / yes |
| Split-based / tile selection | Martinis et al. (2009) *NHESS* 9; Chini et al. (2017) *IEEE TGRS* 55 | select tiles with bimodal histograms (Ashman's D > 2 on a 2-component Gaussian fit) and derive one threshold | as above | none | O(N) | needs enough water in the scene | IoU | yes / yes |
| Change detection | Twele et al. (2016) *IJRS* 37 | log-ratio Δσ° < −3 dB with HAND > 15 m exclusion | pre/post S1, DEM | none | O(N) | needs same-geometry pre-event image | IoU | yes / yes |
| Speckle filtering | Lee (1980) *IEEE PAMI* 2 | adaptive MMSE filter, ENL ≈ 4.4 (IW GRDH) | σ° linear | none | O(N) | smooths edges | — | yes |
| Benchmark dataset | Bonafilia et al. (2020) Sen1Floods11, CVPR-W | 446 hand-labelled 512×512 chips, 11 events | S1, S2, labels, JRC water | — | — | labels from S2; S1/S2 up to days apart | event holdout | CC BY 4.0 |
| CNN segmentation (U-Net) | Ronneberger et al. (2015); used on Sen1Floods11 by Bonafilia et al. (2020) | encoder-decoder | S1 chips | labelled chips, GPU preferred | high | Not implemented: no GPU, small labelled set; baselines first |  | — |
| SegFormer | Xie et al. (2021) NeurIPS | transformer segmentation | — | pretrained weights + GPU | high | Not implemented (same reasons) | | — |

**Selected:** Lee filter + split-based Otsu on VH (default), global Otsu/KI and VV variants, log-ratio change detection, optical NDWI/MNDWI/AWEI, and three per-pixel scikit-learn baselines (logistic regression, random forest — Breiman 2001, histogram gradient boosting) on 6 SAR features.

## 2. Flood susceptibility and hydrological context

| Method | Reference | Notes |
|---|---|---|
| HAND | Rennó et al. (2008) *RSE* 112; Nobre et al. (2011) *J. Hydrol.* 404 | height above nearest drainage along D8 flow paths |
| Depression filling | Barnes, Lehman & Mulla (2014) *Computers & Geosciences* 62 | priority-flood + ε |
| D8 flow directions | O'Callaghan & Mark (1984) *CVGIP* 28 | steepest descent |
| TWI | Beven & Kirkby (1979) *Hydrol. Sci. Bull.* 24 | ln(a / tan β) |
| GloFAS | Harrigan et al. (2020) *ESSD* 12 (GloFAS-ERA5 reanalysis) | external hydrological model (LISFLOOD); used as context, not re-run |
| ML susceptibility (LR/RF/GB) | widely published; requires flood inventories | **not implemented** — no validated Indian flood inventory reachable; would otherwise learn from unvalidated labels |

## 3. Atmospheric hazards and forecast post-processing

| Topic | Reference | Use |
|---|---|---|
| Model Output Statistics | Glahn & Lowry (1972) *J. Appl. Meteor.* 11 | linear MOS per lead time |
| Verification | Wilks (2019) *Statistical Methods in the Atmospheric Sciences*, 4th ed. | MAE, RMSE, bias, skill, Brier, reliability, CRPS |
| CRPS | Gneiting & Raftery (2007) *JASA* 102; Gneiting et al. (2005) *MWR* 133; Ferro (2014) *QJRMS* 140 | ensemble/Gaussian CRPS |
| Convective ingredients | Markowski & Richardson (2010) *Mesoscale Meteorology in Midlatitudes*; Taszarek et al. (2020) *J. Climate* 33 (WMAXSHEAR) | descriptive environment indicators |
| ML weather models | GraphCast (Lam et al. 2023 *Science*), Pangu-Weather (Bi et al. 2023 *Nature*), FourCastNet (Pathak et al. 2022), Aurora (Bodnar et al. 2025 *Nature*) | **Not run.** Global inference needs ERA5/IFS initial conditions (hundreds of MB–GB per step) and GPUs for practical runtimes; licences differ (GraphCast weights CC BY-NC-SA; Pangu weights non-commercial; Aurora MIT code with separate weight terms). Voyed consumes established NWP via Open-Meteo instead. |

**Selected:** indicators + per-lead post-processing (persistence, climatology, additive bias correction, linear MOS, gradient-boosting MOS, gradient-boosting quantile regression), evaluated by lead time with skill claimed only where a day-block bootstrap shows improvement over raw NWP **and** persistence.

## 4. Wildfire

Van Wagner (1987) Canadian FWI System (Forestry Tech. Rep. 35); Lawson & Armitage (2008) latitude-adjusted day lengths; Ester et al. (1996) DBSCAN for detection clustering; Schroeder et al. (2014) *RSE* 143 VIIRS 375 m active fire product (FIRMS). Fire spread models (e.g. Rothermel 1972) need fuel models and were **not** implemented.

## 5. Heat

IMD heat-wave criteria (IMD Weather Services FAQ); Perkins & Alexander (2013) *J. Climate* 26 percentile heatwave definitions; Rothfusz (1990) NWS heat index; Stull (2011) *J. Appl. Meteor. Climatol.* 50 wet-bulb approximation.

## 6. Drought

McKee, Doesken & Kleist (1993) SPI; Lloyd-Hughes & Saunders (2002) *Int. J. Climatol.* 22 (zero-precipitation handling); Vicente-Serrano et al. (2010) *J. Climate* 23 SPEI; Hargreaves & Samani (1985); Allen et al. (1998) FAO-56; Kogan (1995) VCI/TCI/VHI; WMO (2012) SPI User Guide (WMO-No. 1090).

## 7. Tropical cyclones

Knapp et al. (2010) *BAMS* 91 IBTrACS; IMD cyclone classification (RSMC New Delhi). ML intensity/track post-processing was **not** attempted: no official forecast archive for the North Indian Ocean was reachable to train or verify against.

## 8. Change detection

Malila (1980) change vector analysis; Byrne et al. (1980) / Deng et al. (2008) PCA change; Liu, Ting & Zhou (2008) Isolation Forest; Pettitt (1979) change-point test.

## 9. Data fusion and probabilistic forecasting

Decision-level fusion with explicit disagreement; naive-Bayes fusion only with validated POD/POFD (otherwise refused). Calibration by isotonic regression (Zadrozny & Elkan 2002); extreme values by GEV (Coles 2001, *An Introduction to Statistical Modeling of Extreme Values*).

## 10. Infrastructure exposure

Exposure = spatial/temporal coincidence (hazard footprint ∩ asset geometry; forecast threshold exceedance). Vulnerability and consequence modelling is Phase 6; no fragility functions are applied here.
