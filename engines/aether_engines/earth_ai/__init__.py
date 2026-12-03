"""Phase 4 Earth AI engines (pure, network-free).

Modules
-------
metrics          verification scores (categorical, continuous, probabilistic) with block-bootstrap intervals
datasets         dataset versions/cards, leakage-safe splits (group, spatial-block, temporal), sampling
model_registry   model cards, statuses, safe artefact persistence (JSON / skops allow-list, SHA-256 verified)
experiments      reproducible experiment runs (config, seed, logs, metrics, hardware, timing, peak RSS)
flood            AETHER-FLD-001 satellite flood detection (optical indices, SAR thresholding/change detection, ML baselines)
hydrology        AETHER-FLD-002 static flood susceptibility screening (D8, flow accumulation, HAND, TWI) and forecast hazard context
atmosphere       AETHER-ATM-001 severe-weather indicators and NWP post-processing with lead-time evaluation
fusion           AETHER-FUS-001 multimodal alignment with effective-resolution tracking, feature/decision fusion
forecasting      AETHER-PRD-001 forecast records, abstention, calibration, ensembles, extreme-value analysis
heatwave         AETHER-HTW-001 regional heatwave definitions (IMD), heat index, wet-bulb, percentiles, duration
wildfire         AETHER-FIR-001 FIRMS clustering, event tracking, proximity, Canadian FWI system
drought          AETHER-DRT-001 SPI, SPEI, VCI/TCI/VHI with reference-period checks
cyclone          AETHER-CYC-001 IBTrACS tracks, interpolation, proximity and wind-radius exposure
change           AETHER-CHG-001 change detection (index differencing, CVA, PCA, Isolation Forest, Pettitt)
hazard_exposure  hazard-geometry and forecast exposure for registered infrastructure
explain          deterministic structured explanations for every Phase 4 result
"""
