"""AETHER-THR-001 — operational threshold evaluation (v0.1.0).

Evaluates asset-specific limits that an authorised user configured, with their source, against time series of
observations, model output and forecasts. It does not supply limits: there are no category defaults.

Classification per threshold / condition group:
  threshold_exceeded        the condition held for at least the configured duration
  approaching_limits        within the configured margin of the limit, or exceeded for less than the duration
  within_limits             evaluable data present and neither of the above
  insufficient_information  no data, stale data, unit mismatch, or no thresholds

Boundary convention (tested): a value exactly equal to the limit is NOT an exceedance ("above" means v > limit,
"below" means v < limit); it is 'approaching' when a margin is configured.

These classes are comparisons with user-configured numbers. They are not structural safety certification,
operational clearance, or a prediction of failure.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from statistics import median
from typing import Any, Literal

ENGINE = {"id": "AETHER-THR-001", "version": "0.1.0"}
DISCLAIMER = ("Threshold classes compare data with limits configured by your organisation. They are not structural "
              "safety certification, operational clearance, or failure predictions.")
CLASS_ORDER = {"insufficient_information": 0, "within_limits": 1, "approaching_limits": 2, "threshold_exceeded": 3}
OBSERVED_KINDS = {"direct_observation", "satellite_derived", "model_output", "reanalysis", "derived_index"}
FORECAST_KINDS = {"forecast"}
SOURCE_TYPES = ("manufacturer_specification", "operator_defined", "engineering_standard", "research_assumption")


@dataclass(frozen=True)
class Threshold:
    id: str
    name: str
    variable: str
    operator: Literal["above", "below"]
    limit: float
    unit: str
    source_type: str
    source_reference: str
    approach_margin: float | None = None
    min_duration_minutes: float = 0.0
    condition_group: str | None = None
    applies_to: Literal["observed", "forecast", "both"] = "both"

    def __post_init__(self):
        if self.operator not in ("above", "below"):
            raise ValueError("operator must be 'above' or 'below'")
        if self.source_type not in SOURCE_TYPES:
            raise ValueError(f"source_type must be one of {SOURCE_TYPES}")
        if not (self.source_reference or "").strip():
            raise ValueError("every threshold must cite its source (datasheet, operator procedure, standard or stated assumption)")
        if self.approach_margin is not None and self.approach_margin < 0:
            raise ValueError("approach_margin must be ≥ 0")
        if self.min_duration_minutes < 0:
            raise ValueError("min_duration_minutes must be ≥ 0")
        if self.applies_to not in ("observed", "forecast", "both"):
            raise ValueError("applies_to must be observed, forecast or both")


@dataclass(frozen=True)
class Point:
    time: datetime
    value: float | None
    kind: str


@dataclass
class SeriesInput:
    variable: str
    unit: str
    points: list[Point]
    source: str = ""
    resolution: str = ""
    max_age_hours: float | None = 6.0     # observed part older than this → stale


@dataclass
class Result:
    threshold_ids: list[str]
    name: str
    classification: str
    reason: str
    data_part: str                        # observed | forecast
    worst_value: float | None = None
    worst_time: str | None = None
    first_exceedance: str | None = None
    exceedance_duration_minutes: float | None = None
    lead_time_hours: float | None = None
    points_evaluated: int = 0
    details: dict[str, Any] = field(default_factory=dict)


def _exceeds(t: Threshold, v: float) -> bool:
    return v > t.limit if t.operator == "above" else v < t.limit


def _approaches(t: Threshold, v: float) -> bool:
    if t.approach_margin is None:
        return False
    return (t.limit - t.approach_margin <= v <= t.limit) if t.operator == "above" else (t.limit <= v <= t.limit + t.approach_margin)


def _step(times: Sequence[datetime]) -> timedelta:
    if len(times) < 2:
        return timedelta(0)
    return timedelta(seconds=median((b - a).total_seconds() for a, b in zip(times, times[1:], strict=False)))


def _runs(flags: list[tuple[datetime, bool]], step: timedelta) -> list[tuple[datetime, datetime, int]]:
    """Consecutive True runs; a gap larger than 1.5 × step breaks a run. Returns (start, end, n)."""
    runs, cur = [], []
    for t, f in flags:
        if f and cur and step and (t - cur[-1]) > step * 1.5:
            runs.append(cur)
            cur = []
        if f:
            cur.append(t)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return [(r[0], r[-1], len(r)) for r in runs]


def _duration(run: tuple[datetime, datetime, int], step: timedelta) -> float:
    s, e, _ = run
    return ((e - s) + step).total_seconds() / 60.0   # each sample represents one interval


def _part_points(s: SeriesInput, part: str) -> list[Point]:
    kinds = OBSERVED_KINDS if part == "observed" else FORECAST_KINDS
    return sorted((p for p in s.points if p.kind in kinds), key=lambda p: p.time)


def _evaluate_group(ths: list[Threshold], series: dict[str, SeriesInput], part: str, now: datetime) -> Result:
    name = " AND ".join(t.name for t in ths)
    ids = [t.id for t in ths]
    for t in ths:
        s = series.get(t.variable)
        if s is None:
            return Result(ids, name, "insufficient_information", f"no data for {t.variable}", part)
        if s.unit != t.unit:
            return Result(ids, name, "insufficient_information", f"unit mismatch for {t.variable}: data in {s.unit}, threshold in {t.unit}", part)
    per_var: dict[str, dict[datetime, float]] = {}
    for t in ths:
        pts = [p for p in _part_points(series[t.variable], part) if p.value is not None]
        if not pts:
            return Result(ids, name, "insufficient_information", f"no {part} values for {t.variable}", part)
        if part == "observed":
            age_h = (now - pts[-1].time).total_seconds() / 3600
            lim = series[t.variable].max_age_hours
            if lim is not None and age_h > lim:
                return Result(ids, name, "insufficient_information",
                              f"latest {t.variable} value is {age_h:.1f} h old (> {lim} h): stale", part,
                              details={"latest_time": pts[-1].time.isoformat()})
        per_var[t.variable] = {p.time: float(p.value) for p in pts}
    common = sorted(set.intersection(*(set(v) for v in per_var.values())))
    if not common:
        return Result(ids, name, "insufficient_information", "conditions have no common timestamps", part)
    step = _step(common)
    flags, approach_any = [], False
    worst_v, worst_t, worst_excess = None, None, None
    for ts in common:
        ok = True
        for t in ths:
            v = per_var[t.variable][ts]
            if not _exceeds(t, v):
                ok = False
            if _approaches(t, v):
                approach_any = True
        flags.append((ts, ok))
        t0 = ths[0]
        v0 = per_var[t0.variable][ts]
        excess = (v0 - t0.limit) if t0.operator == "above" else (t0.limit - v0)
        if worst_excess is None or excess > worst_excess:
            worst_excess, worst_v, worst_t = excess, v0, ts
    need = max(t.min_duration_minutes for t in ths)
    runs = _runs(flags, step)
    qualifying = [r for r in runs if _duration(r, step) >= need]
    longest = max((_duration(r, step) for r in runs), default=0.0)
    res = Result(ids, name, "within_limits", "all evaluated values within configured limits", part,
                 worst_value=worst_v, worst_time=worst_t.isoformat() if worst_t else None, points_evaluated=len(common),
                 details={"sample_interval_minutes": step.total_seconds() / 60, "required_duration_minutes": need,
                          "limits": [{"variable": t.variable, "operator": t.operator, "limit": t.limit, "unit": t.unit,
                                      "source_type": t.source_type, "source_reference": t.source_reference} for t in ths]})
    if qualifying:
        first = qualifying[0][0]
        res.classification = "threshold_exceeded"
        res.first_exceedance = first.isoformat()
        res.exceedance_duration_minutes = round(max(_duration(r, step) for r in qualifying), 1)
        res.reason = (f"condition held for {res.exceedance_duration_minutes:.0f} min"
                      + (f" (≥ required {need:.0f} min)" if need else ""))
        if part == "forecast":
            res.lead_time_hours = round((first - now).total_seconds() / 3600, 1)
    elif runs:
        res.classification = "approaching_limits"
        res.reason = f"condition met for at most {longest:.0f} min, shorter than the required {need:.0f} min"
        res.exceedance_duration_minutes = round(longest, 1)
    elif approach_any:
        res.classification = "approaching_limits"
        res.reason = "values within the configured approach margin of a limit"
    return res


def evaluate(thresholds: Iterable[Threshold], series: dict[str, SeriesInput], now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    ths = list(thresholds)
    if not ths:
        return {"engine": ENGINE, "overall": "insufficient_information", "reason": "no operational thresholds configured",
                "results": [], "disclaimer": DISCLAIMER}
    groups: dict[str, list[Threshold]] = defaultdict(list)
    for t in ths:
        groups[t.condition_group or f"__single__{t.id}"].append(t)
    results: list[Result] = []
    for gk, members in groups.items():
        parts = ("observed", "forecast")
        applies = {m.applies_to for m in members}
        if len(applies) > 1 and "both" not in applies:
            results.append(Result([m.id for m in members], gk, "insufficient_information",
                                  "conditions in one group must apply to the same data part", "observed"))
            continue
        for part in parts:
            if all(m.applies_to in (part, "both") for m in members):
                results.append(_evaluate_group(members, series, part, now))
    evaluable = [r for r in results if r.classification != "insufficient_information"]
    overall = max((r.classification for r in evaluable), key=CLASS_ORDER.get, default="insufficient_information")
    return {"engine": ENGINE, "evaluated_at": now.isoformat(), "overall": overall,
            "results": [r.__dict__ for r in results], "disclaimer": DISCLAIMER,
            "notes": ["Observed part uses direct observations, satellite-derived values, model analysis/past hours and reanalysis; "
                      "forecast part uses forecast values only, with lead time from the evaluation time."]}
