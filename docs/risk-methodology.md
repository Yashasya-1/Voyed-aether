# Infrastructure risk methodology (design, Phase 6)

Status: **not implemented**. This document fixes the rules the implementation must follow.

## Structure
Risk is assessed per (asset, hazard, time window) from four components, each an ordinal level 0–4
with a written definition:

| Component | Meaning | Example evidence |
|---|---|---|
| H — Hazard | Intensity of the environmental driver at the asset | Forecast 24-h rainfall vs. return-period thresholds; Kp/G-scale |
| E — Exposure | Whether and how much the asset is in the hazard footprint | Distance to flood extent; orbital altitude band |
| V — Vulnerability | Asset susceptibility given its specification | User-supplied thresholds, engineering standards |
| C — Consequence | Criticality of loss of function | Asset criticality 1–5 |

## Score
`R = H × E × V × C` mapped to classes by fixed thresholds (to be calibrated during Phase 6). The
score is an **ordinal index**: "higher means more concern", nothing more. It is not a probability and
is never displayed as a percentage. Each stored assessment carries `score_definition` text.

A probability may be shown only for a hazard model that has passed a calibration study
(reliability diagram and Brier score against a climatology baseline on held-out history).

## Abstention
The engine returns `insufficient_information` (and lists `missing_information`) when any of H, E, V
lacks the inputs it needs, when the hazard data is stale or unavailable, or when the asset has no
location/orbital elements. It never fills gaps with defaults silently.

## Output contract
Detected hazards, exposure estimate, potential operational impacts, class, confidence (low/medium/high
with reasons), evidence (each linked to an observation/forecast row and its data class), advisory
recommended actions, missing information, limitations. All recommendations are advisory until reviewed
by qualified professionals.

## AI assistant constraints (Phase 6)
The language model receives only engine outputs and database records, and may explain them. It may not
produce measurements, forecasts, orbital positions or safety conclusions of its own. The provider sits
behind an interface (`LLMProvider`) so it can be replaced; the platform works without any paid LLM.
