"""Deterministic structured explanations for Phase 4 results.

Every explanation answers the same eight questions from fields present in the result. Nothing is
invented: absent fields produce "not available" statements. An optional language model may rephrase
these sections for readability but must never add measurements, forecasts or probabilities.
"""

from __future__ import annotations

from typing import Any

SECTIONS = ("what", "model", "observations", "method", "exposed_assets", "uncertainty", "assumptions", "cannot_determine")
GENERIC_CANNOT = ["damage, failure or loss at any asset", "conditions between observation times", "anything outside the processed area"]


def _na(x: Any, text: str = "not available") -> Any:
    return text if x in (None, [], {}, "") else x


def explain(kind: str, result: dict[str, Any], model: dict[str, Any] | None = None, sources: list[dict[str, Any]] | None = None,
            exposure: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    model = model or {}
    status = result.get("status", "ok")
    if status in ("abstained", "refused"):
        what = f"No result was produced: {result.get('reason', 'the model abstained')}."
    else:
        what = {
            "flood_detection": lambda r: f"Surface water / flood classification. {r.get('summary', '')}".strip(),
            "flood_susceptibility": lambda r: "Static terrain-based flood susceptibility screening (not a forecast).",
            "atmospheric": lambda r: "Model-forecast atmospheric environment indicators and, where available, post-processed point forecasts.",
            "heatwave": lambda r: "Extreme-temperature days and heat-wave criteria at the location.",
            "wildfire": lambda r: "Satellite thermal-anomaly clusters and/or fire-weather indices.",
            "drought": lambda r: f"Drought index {r.get('index', '')} ({r.get('drought_type', 'type not stated')} drought).",
            "cyclone": lambda r: "Historical or officially forecast cyclone track proximity to assets.",
            "change": lambda r: "Statistical change between two observations.",
            "fusion": lambda r: "Aligned multi-source data stack.",
            "forecast_exposure": lambda r: f"Forecast threshold evaluation: overall class '{r.get('overall')}'.",
        }.get(kind, lambda r: kind)(result)
    sections = {
        "what": what,
        "model": _na(f"{model.get('model_id', result.get('engine', {}).get('id'))} v{model.get('version', result.get('engine', {}).get('version'))}"
                     f" — status {model.get('status', 'algorithmic (no trained artefact)')}"),
        "observations": _na([f"{s.get('provider', s.get('source_id', '?'))}: {s.get('dataset', '')} ({s.get('kind', 'kind not stated')}, {s.get('time', 'time not stated')})"
                             for s in (sources or [])]),
        "method": _na(result.get("method") or result.get("methodology") or model.get("algorithm")),
        "exposed_assets": _na([f"{e.get('asset_name')}: {e.get('status', e.get('overall'))}" + (f", {e['distance_m']:.0f} m" if e.get("distance_m") is not None else "")
                               for e in (exposure or []) if e.get("exposed") or e.get("overall") in ("threshold_exceeded", "approaching_limits")],
                              "no registered asset in the analysed area is exposed"),
        "uncertainty": _na(result.get("uncertainty"), "no calibrated uncertainty is available for this result"),
        "assumptions": _na(result.get("assumptions") or result.get("limitations") or model.get("known_limitations")),
        "cannot_determine": list(result.get("cannot_determine") or []) + GENERIC_CANNOT,
    }
    return {"kind": kind, "sections": sections, "generated_by": "deterministic template (no language model)",
            "text": "\n".join(f"{k.replace('_', ' ').capitalize()}: {v if isinstance(v, str) else '; '.join(map(str, v)) if isinstance(v, list) else v}" for k, v in sections.items())}
