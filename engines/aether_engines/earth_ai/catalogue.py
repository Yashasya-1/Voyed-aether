"""Phase 4 model and dataset catalogue — the single source for registry.json, the database seed and the API.

Statuses are assigned from evidence, never optimism:
  software_tested           unit/analytic tests pass; no real-data evaluation yet
  scientifically_evaluated  evaluated on real, independent data with a documented protocol (scope stated)
  validated_within_scope    meets pre-stated acceptance criteria on independent real data (none in Phase 4)
  experimental              implemented; tests incomplete or trained artefact not yet produced
  blocked                   required data/compute unavailable
"""

from __future__ import annotations

from typing import Any

from .model_registry import ModelCard

SEN1FLOODS11 = "Bonafilia et al. (2020) Sen1Floods11, CVPR Workshops 210–211"
COMMON_FLOOD_LIMITS = ["Open water only; flooded vegetation and urban flooding are frequently missed.",
                       "Smooth dry surfaces and radar shadow can appear as water without a pre-event image."]


def _card(model_id: str, name: str, engine: str, objective: str, algorithm: str, status: str, refs: list[str], limits: list[str],
          compute: str, version: str = "0.1.0", **kw) -> ModelCard:
    return ModelCard(model_id=model_id, name=name, version=version, engine=engine, objective=objective, algorithm=algorithm, status=status,
                     references=refs, known_limitations=limits, computational_requirements=compute, **kw)


MODELS: list[ModelCard] = [
    _card("fld001-sar-splitbased-otsu-vh", "SAR water — split-based Otsu on Lee-filtered VH", "AETHER-FLD-001",
          "Open surface-water mapping from Sentinel-1 VH backscatter", "Lee 7×7 → bimodal tiles (GMM Ashman D > 2) → Otsu threshold",
          "software_tested", ["Otsu (1979)", "Lee (1980)", "Martinis et al. (2009)", "Chini et al. (2017)", SEN1FLOODS11], COMMON_FLOOD_LIMITS,
          "CPU; < 1 s per 512×512 chip", hyperparameters={"tile": 64, "ashman_min": 2.0, "lee_window": 7, "enl": 4.4}),
    _card("fld001-sar-otsu-vh-lee", "SAR water — global Otsu on Lee-filtered VH", "AETHER-FLD-001", "Open surface-water mapping", "Lee 7×7 → Otsu",
          "software_tested", ["Otsu (1979)", "Lee (1980)"], COMMON_FLOOD_LIMITS, "CPU; < 1 s per chip"),
    _card("fld001-sar-ki-vh-lee", "SAR water — Kittler–Illingworth on Lee-filtered VH", "AETHER-FLD-001", "Open surface-water mapping",
          "Lee 7×7 → minimum-error threshold", "software_tested", ["Kittler & Illingworth (1986)"], COMMON_FLOOD_LIMITS, "CPU; < 1 s per chip"),
    _card("fld001-sar-change-detection", "SAR flood — log-ratio change detection", "AETHER-FLD-001", "New water relative to a pre-event image",
          "post water (threshold) ∧ Δσ° ≤ −3 dB ∧ not water before", "software_tested", ["Twele et al. (2016)"],
          COMMON_FLOOD_LIMITS + ["Requires a pre-event image from the same orbit/geometry."], "CPU"),
    _card("fld001-optical-awei-nsh", "Optical water — AWEInsh > 0", "AETHER-FLD-001", "Open water from Sentinel-2", "AWEInsh threshold 0",
          "software_tested", ["Feyisa et al. (2014)"], ["Clouds/shadows block the view; L1C TOA differs from the surface-reflectance calibration."], "CPU"),
    _card("fld001-optical-mndwi", "Optical water — MNDWI > 0", "AETHER-FLD-001", "Open water from Sentinel-2", "MNDWI threshold 0",
          "software_tested", ["Xu (2006)"], ["Built-up and bright soil can exceed 0; clouds block the view."], "CPU"),
    _card("fld001-sar-logistic", "SAR water — logistic regression (6 features)", "AETHER-FLD-001", "Per-pixel water probability",
          "Standardised logistic regression on VV, VH, VV−VH, Lee VV/VH, VH local SD", "experimental", [SEN1FLOODS11],
          ["Trained artefact produced only by the event-holdout experiment (GitHub Actions); none bundled."], "CPU; seconds"),
    _card("fld001-sar-random-forest", "SAR water — random forest", "AETHER-FLD-001", "Per-pixel water classification", "RandomForest 100 trees, depth 14",
          "experimental", [SEN1FLOODS11, "Breiman (2001)"], ["As above."], "CPU; ~1 min training"),
    _card("fld001-sar-gradient-boosting", "SAR water — histogram gradient boosting", "AETHER-FLD-001", "Per-pixel water classification",
          "HistGradientBoosting 200 iterations", "experimental", [SEN1FLOODS11], ["As above."], "CPU; ~1 min training"),
    _card("fld002-hand-screening", "Static flood susceptibility — HAND classes", "AETHER-FLD-002", "Terrain-based relative susceptibility (not a forecast)",
          "priority-flood fill → D8 → accumulation → HAND, TWI; classes 5/15 m", "software_tested",
          ["Rennó et al. (2008)", "Nobre et al. (2011)", "Barnes et al. (2014)", "Beven & Kirkby (1979)"],
          ["Not calibrated against observed floods.", "Ignores defences, rainfall and river state."], "CPU; ≤ 1 M cells in-process"),
    _card("atm001-indicators", "Severe-weather environment indicators", "AETHER-ATM-001", "Describe NWP-forecast convective/rain/pressure environment",
          "CAPE, CIN, 10 m–500 hPa shear, WMAXSHEAR, IMD 24-h rain categories, pressure tendency", "software_tested",
          ["Taszarek et al. (2020)", "Markowski & Richardson (2010)", "IMD rainfall categories"], ["Indicators of environment, not storm forecasts."], "CPU; ms"),
    _card("atm001-mos-t2m", "2 m temperature post-processing (bias correction, linear MOS, GBM MOS, quantile GBM)", "AETHER-ATM-001",
          "Station-level correction of NWP 2 m temperature by lead day", "OLS / HistGradientBoosting (squared + pinball loss)", "blocked",
          ["Glahn & Lowry (1972) MOS", "Wilks (2019)"], ["Archived forecasts and station observations not reachable from the build environment; experiment runs in GitHub Actions."],
          "CPU; < 1 min per lead bucket"),
    _card("fus001-alignment", "Multimodal alignment and decision fusion", "AETHER-FUS-001", "Align layers without false precision; fuse detections",
          "aggregate fine→coarse; nearest coarse→fine with effective resolution; AND/OR/majority; naive Bayes only with validated POD/POFD",
          "software_tested", ["—"], ["Conditional-independence assumption in Bayesian fusion is often violated."], "CPU"),
    _card("prd001-isotonic-calibration", "Probability calibration (isotonic) with gate", "AETHER-PRD-001", "Issue probabilities only when calibrated",
          "isotonic regression fitted on one period, evaluated on a later period; ECE ≤ 0.05 and n ≥ 200", "software_tested",
          ["Zadrozny & Elkan (2002)", "Wilks (2019)"], ["No real calibration record exists yet, so no probabilities are issued in Phase 4."], "CPU"),
    _card("prd001-gev", "Extreme-value return levels (GEV)", "AETHER-PRD-001", "Return levels of annual maxima", "GEV MLE + bootstrap; ≥ 20 years",
          "software_tested", ["Coles (2001)"], ["Stationarity assumed."], "CPU"),
    _card("htw001-imd-percentile", "Heatwave criteria — IMD and percentile", "AETHER-HTW-001", "Extreme-temperature days and heat waves at a location",
          "IMD departure/absolute criteria; Tx90p ≥ 3 days; heat index (Rothfusz); wet bulb (Stull)", "software_tested",
          ["IMD heat-wave criteria", "Perkins & Alexander (2013)", "Rothfusz (1990)", "Stull (2011)"],
          ["Normals from model reanalysis unless station data supplied.", "Single location; IMD declaration needs ≥ 2 stations."], "CPU"),
    _card("fir001-fwi", "Canadian Fire Weather Index System", "AETHER-FIR-001", "Fire-weather danger indices", "Van Wagner (1987) equations with latitude-adjusted day lengths",
          "software_tested", ["Van Wagner (1987)", "Lawson & Armitage (2008)"],
          ["Not validated for Indian fuels.", "Equations cross-checked against CFS cffdrs source; first standard test record reproduced to 0.01."], "CPU"),
    _card("fir001-clustering", "Thermal-anomaly clustering and tracking", "AETHER-FIR-001", "Group FIRMS detections into clusters/events",
          "DBSCAN (haversine, 750 m) per 24 h window; nearest linking ≤ 2 km / 36 h", "software_tested", ["Ester et al. (1996)"],
          ["Detections are thermal anomalies, not confirmed fires.", "No spread prediction."], "CPU"),
    _card("drt001-spi-spei", "SPI and SPEI drought indices", "AETHER-DRT-001", "Standardised precipitation (–evapotranspiration) anomalies",
          "gamma (SPI, mixed zero) / log-logistic PWM (SPEI), Hargreaves PET; ≥ 30-year reference", "software_tested",
          ["McKee et al. (1993)", "Vicente-Serrano et al. (2010)", "Hargreaves & Samani (1985)", "WMO (2012) SPI User Guide"],
          ["Gridded precipitation products differ; results depend on the reference period."], "CPU"),
    _card("cyc001-ibtracs-proximity", "Cyclone track proximity", "AETHER-CYC-001", "Historical/official track proximity and wind-radius exposure",
          "IBTrACS parsing, hourly interpolation, closest approach, quadrant radii", "software_tested", ["Knapp et al. (2010) IBTrACS"],
          ["No Voyed track or intensity forecasts.", "IMD radii not in IBTrACS."], "CPU"),
    _card("chg001-change", "Environmental change detection", "AETHER-CHG-001", "Detect statistical change between observations",
          "index differencing, CVA+Otsu, PCA, Isolation Forest, Pettitt", "experimental", ["Malila (1980)", "Liu et al. (2008)", "Pettitt (1979)"],
          ["Not evaluated on real labelled change data."], "CPU"),
]

DATASETS: list[dict[str, Any]] = [
    {"id": "sen1floods11-sample", "name": "Sen1Floods11 official sample chip (Spain_7370579)", "source": "github.com/cloudtostreet/Sen1Floods11",
     "licence": "CC BY 4.0", "citation": SEN1FLOODS11, "commercial_use": "permitted with attribution", "real_data": True},
    {"id": "sen1floods11-handlabeled", "name": "Sen1Floods11 v1.1 hand-labelled chips (446)", "source": "gs://sen1floods11 (public)",
     "licence": "CC BY 4.0", "citation": SEN1FLOODS11, "commercial_use": "permitted with attribution", "real_data": True},
    {"id": "noaa-isd-lite", "name": "NOAA NCEI ISD-Lite hourly station observations", "source": "ncei.noaa.gov/pub/data/noaa/isd-lite",
     "licence": "US Government work (no restrictions); some non-US station data carry WMO Resolution 40 conditions", "citation": "Smith, Lott & Vose (2011) BAMS 92",
     "commercial_use": "check WMO Res. 40 conditions for non-US stations", "real_data": True},
    {"id": "open-meteo-previous-runs", "name": "Open-Meteo Previous Runs API (archived GFS by lead day)", "source": "previous-runs-api.open-meteo.com",
     "licence": "CC BY 4.0 data; free API non-commercial", "citation": "Open-Meteo.com", "commercial_use": "paid plan required", "real_data": True},
    {"id": "ibtracs-v04r01", "name": "IBTrACS v04r01", "source": "ncei.noaa.gov (IBTrACS)", "licence": "Public domain (NOAA)",
     "citation": "Knapp et al. (2010) BAMS 91", "commercial_use": "permitted", "real_data": True},
    {"id": "glofas-open-meteo", "name": "GloFAS river discharge via Open-Meteo Flood API", "source": "flood-api.open-meteo.com",
     "licence": "CC BY 4.0 (Copernicus EMS); free API non-commercial", "citation": "Harrigan et al. (2020) GloFAS-ERA5", "commercial_use": "paid plan required", "real_data": True},
    {"id": "synthetic-test-fixtures", "name": "Synthetic test fixtures (software testing only)", "source": "engines/tests",
     "licence": "project licence", "citation": "—", "commercial_use": "n/a", "real_data": False},
]


def by_id() -> dict[str, ModelCard]:
    return {c.model_id: c for c in MODELS}
