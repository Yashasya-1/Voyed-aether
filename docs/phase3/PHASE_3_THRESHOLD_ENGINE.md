# Phase 3 — Operational Threshold Engine (AETHER-THR-001 v0.1.0)

Code: `engines/aether_engines/thresholds/thr001.py`. Storage: `operational_thresholds`. API: `/v1/infrastructure/assets/{id}/thresholds`, `PATCH|DELETE /v1/infrastructure/thresholds/{id}`. Evaluated within every terrestrial exposure assessment and monitoring execution.

## 1. Configuration

Each threshold record holds:

- the variable;
- the operator (`above` / `below`);
- the limit, with its unit fixed by the variable (for example °C for air temperature);
- optional `approach_margin`, in the same unit;
- `min_duration_minutes` (0 means instantaneous);
- `condition_group` (all members must hold at the same time);
- `applies_to`: observed (model analysis or past hours), forecast, or both;
- `enabled`;
- **`source_type`** (manufacturer specification, operator-defined, engineering standard, or research assumption);
- **`source_reference`** (required, non-empty).

A threshold without a source is rejected by the engine, the API and the database check (RLS test Q09).

**No universal limits are applied.** The registration wizard offers threshold *names* per asset type (for example "Maximum wind gust tolerance") with empty values. A vitest test asserts that these suggestions carry no numbers.

## 2. Evaluation rules

| Rule | Behaviour (tested) |
|---|---|
| Boundary | A value equal to the limit is **not** an exceedance (`above` means v > limit; `below` means v < limit). It counts as *approaching* when a margin is set. |
| Duration | A run's duration is (last − first) + one sample interval (the median spacing). A gap larger than 1.5 × the interval breaks a run. A run shorter than the required duration is classed *approaching*, and its length is reported. |
| Multiple conditions | Members of a group are evaluated at common timestamps. The group is exceeded only where all members are exceeded at once. Members must target the same data part. |
| Forecast | Forecast values are evaluated separately from analysis values. The **lead time** to the first qualifying exceedance is measured from the evaluation time. |
| Missing values | Null values are ignored. No values in the part, or no common timestamps, gives *insufficient information*. |
| Stale data | Monitoring passes `max_age_hours = 3` for the observed part. Older data gives *insufficient information*, with the age stated. |
| Units | A threshold unit that differs from the data unit gives *insufficient information* (unit mismatch). Values are never converted silently. |
| No thresholds | The overall result is *insufficient information*: "no operational thresholds configured" (exposure only). |
| Overall result | The worst class among evaluable results: exceeded > approaching > within. |

## 3. Classes and their meaning

| Class | Meaning |
|---|---|
| Within configured limits | evaluable data present; no limit approached or exceeded |
| Approaching configured limits | within the margin, or exceeded for less than the required duration |
| Threshold exceeded | the condition held for at least the required duration |
| Insufficient information | no thresholds, no data, stale data, or a unit mismatch |

Every result carries this disclaimer: *"Threshold classes compare data with limits configured by your organisation. They are not structural safety certification, operational clearance, or failure predictions."*

## 4. Spatial aggregation

For extended assets the engine evaluates the spatial worst case across sampling points: the maximum for `above` limits and the minimum for `below` limits. An exceedance anywhere on the asset is therefore detected; where on the asset it happened is available in the per-point data.

## 5. Monitoring intervals

Monitoring intervals are configurable per asset (60–10,080 min). See `PHASE_3_MONITORING_ARCHITECTURE.md`.

## 6. Tests

Seven THR-001 engine tests cover:

- boundary equality;
- upper and lower limits;
- duration and the run-length report;
- gap handling;
- missing, stale and unit-mismatch data;
- multi-condition groups with forecast lead time;
- the source requirement.

RLS test Q09 covers the database check. API tests cover exceedance through to the alert.
