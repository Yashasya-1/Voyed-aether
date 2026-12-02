"""AETHER-SW-001 — initial space weather intelligence engine.

Pure function over time series (no network). Identifies:
  * elevated geomagnetic activity            — NOAA G-scale from Kp (official thresholds)
  * solar flare events                       — R-scale from GOES 0.1–0.8 nm flux; events taken from the official SWPC flare list when supplied
  * increased solar wind velocity            — ≥500 km/s "elevated", ≥700 km/s "high" (operational conventions, NOT an official scale)
  * sustained southward Bz                   — Bz_GSM ≤ −10 nT for ≥3 h (Gonzalez et al. 1994 intense-storm interplanetary criterion);
                                               ≤ −5 nT for ≥2 h (moderate criterion)
  * elevated energetic particle flux         — NOAA S-scale from ≥10 MeV protons
  * official alerts                          — passed through verbatim from SWPC
No probabilities or confidence percentages are produced. Impacts are general, not asset-specific.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from .kp import classify_kp
from .scales import dst_storm_category, flare_class, r_scale, s_scale

ENGINE_ID, ENGINE_VERSION = "AETHER-SW-001", "0.2.0"

GENERAL_IMPACTS: dict[str, dict[str, str]] = {
    "geomagnetic": {
        "leo_satellites": "Thermospheric heating increases atmospheric density and drag; orbit predictions degrade.",
        "satellite_communications": "Ionospheric scintillation can degrade UHF–L-band links, notably at high and equatorial latitudes.",
        "gnss": "Ionospheric gradients and scintillation increase positioning errors and risk of loss of lock.",
        "radio": "HF propagation at high latitudes degraded; auroral absorption.",
        "power_grids": "Geomagnetically induced currents possible in long transmission lines, especially at high geomagnetic latitudes.",
    },
    "radio_blackout": {
        "radio": "Sunlit-side HF radio absorption (degradation to blackout) for minutes to hours; low-frequency navigation signals affected.",
        "gnss": "Minor effects on the sunlit side during strong flares.",
    },
    "radiation": {
        "leo_satellites": "Increased single-event upsets; polar-orbit and high-inclination spacecraft most exposed.",
        "satellite_communications": "Possible upsets in onboard electronics; star-tracker noise.",
        "radio": "Polar cap absorption degrades HF propagation through polar regions.",
    },
    "solar_wind": {
        "leo_satellites": "High-speed streams can drive geomagnetic activity and associated drag increases.",
    },
}


@dataclass
class Detection:
    event_type: str
    start: datetime
    end: datetime
    level: str | None
    methodology: str
    threshold: dict[str, Any]
    measurements: dict[str, Any]
    sources: list[str]
    data_quality: dict[str, Any]
    limitations: list[str]
    impacts: dict[str, str] = field(default_factory=dict)
    official: bool = False

    @property
    def event_id(self) -> str:
        h = hashlib.sha1(f"{ENGINE_ID}|{self.event_type}|{self.start.isoformat()}|{self.level}".encode(), usedforsecurity=False).hexdigest()[:12]
        return f"SW-{self.start:%Y%m%dT%H%M}-{self.event_type}-{h}"

    def to_dict(self) -> dict[str, Any]:
        return {"event_id": self.event_id, "engine": ENGINE_ID, "engine_version": ENGINE_VERSION, "event_type": self.event_type,
                "location": "global (geospace)", "start": self.start.isoformat(), "end": self.end.isoformat(), "level": self.level,
                "methodology": self.methodology, "threshold": self.threshold, "supporting_measurements": self.measurements,
                "source_datasets": self.sources, "data_quality": self.data_quality, "limitations": self.limitations,
                "general_impacts": self.impacts, "official_classification": self.official}


Series = Sequence[tuple[datetime, float | None]]


def _runs(series: Series, pred, max_gap: timedelta) -> list[list[tuple[datetime, float]]]:
    """Contiguous runs where pred(value) holds; a gap > max_gap between samples ends a run (no interpolation)."""
    runs, cur, last_t = [], [], None
    for t, v in series:
        if v is None:
            continue
        if cur and last_t is not None and t - last_t > max_gap:
            runs.append(cur)
            cur = []
        if pred(v):
            cur.append((t, v))
        elif cur:
            runs.append(cur)
            cur = []
        last_t = t
    if cur:
        runs.append(cur)
    return runs


def _quality(series: Series, cadence: timedelta) -> dict[str, Any]:
    vals = [v for _, v in series]
    n = len(vals)
    missing = sum(v is None for v in vals)
    span = (series[-1][0] - series[0][0]) if n > 1 else timedelta(0)
    expected = int(span / cadence) + 1 if n else 0
    return {"samples": n, "missing_values": missing, "expected_samples": expected,
            "coverage_fraction": round((n - missing) / expected, 3) if expected else 0.0}


def detect_geomagnetic(kp: Series, source: str, status: str) -> list[Detection]:
    out = []
    for run in _runs(kp, lambda v: classify_kp(v)[0] is not None, timedelta(hours=3, minutes=1)):
        peak_t, peak = max(run, key=lambda x: x[1])
        g, label = classify_kp(peak)
        out.append(Detection("geomagnetic_storm", run[0][0], run[-1][0] + timedelta(hours=3), g, "NOAA G-scale from 3-hourly Kp (integer part of Kp)",
                             {"scale": "NOAA G", "G1": "Kp≥5", "G5": "Kp=9"}, {"peak_kp": peak, "peak_interval_start": peak_t.isoformat(), "intervals": len(run)},
                             [source], {**_quality(kp, timedelta(hours=3)), "index_status": status},
                             ["Kp is 3-hourly and planetary; it does not resolve regional intensity.",
                              "Real-time Kp is provisional; definitive values come from GFZ Potsdam."] if status != "definitive" else
                             ["Kp is 3-hourly and planetary; it does not resolve regional intensity."],
                             GENERAL_IMPACTS["geomagnetic"], official=True))
    return out


def detect_radio_blackouts(xray: Series, source: str, official_flares: list[dict] | None = None) -> list[Detection]:
    if official_flares is not None:  # prefer SWPC's own event list over our own threshold crossing
        out = []
        for f in official_flares:
            lvl, label = r_scale(f["max_xrlong_w_m2"])
            if lvl is None:
                continue
            t0 = datetime.fromisoformat(f["begin_time"])
            t1 = datetime.fromisoformat(f["end_time"]) if f.get("end_time") else datetime.fromisoformat(f["max_time"])
            out.append(Detection("radio_blackout", t0, t1, lvl, "NOAA R-scale applied to peak flux of an official SWPC flare event",
                                 {"scale": "NOAA R", "R1": "M1 (1e-5 W/m2)"}, {"flare_class": f["max_class"], "peak_flux_w_m2": f["max_xrlong_w_m2"], "peak_time": f["max_time"]},
                                 [source + " (official flare list)"], {"satellite": f.get("satellite")},
                                 ["R-scale describes dayside HF radio impact; it is not a measure of CME occurrence."],
                                 GENERAL_IMPACTS["radio_blackout"], official=True))
        return out
    out = []
    for run in _runs(xray, lambda v: v >= 1e-5, timedelta(minutes=5)):
        peak_t, peak = max(run, key=lambda x: x[1])
        lvl, _ = r_scale(peak)
        out.append(Detection("radio_blackout", run[0][0], run[-1][0], lvl, "Threshold crossing of GOES 0.1–0.8 nm flux at M1 (1e-5 W/m2); NOAA R-scale from the peak",
                             {"scale": "NOAA R", "onset_threshold_w_m2": 1e-5}, {"flare_class": flare_class(peak), "peak_flux_w_m2": peak, "peak_time": peak_t.isoformat()},
                             [source], _quality(xray, timedelta(minutes=1)),
                             ["Event boundaries from a simple threshold crossing differ from SWPC's official flare start/end definitions.",
                              "Electron contamination can bias the 0.05–0.4 nm channel; only 0.1–0.8 nm is used."], GENERAL_IMPACTS["radio_blackout"]))
    return out


def detect_radiation_storms(protons: Series, source: str) -> list[Detection]:
    out = []
    for run in _runs(protons, lambda v: v >= 10.0, timedelta(minutes=15)):
        peak_t, peak = max(run, key=lambda x: x[1])
        lvl, _ = s_scale(peak)
        out.append(Detection("solar_radiation_storm", run[0][0], run[-1][0], lvl, "NOAA S-scale from GOES ≥10 MeV integral proton flux",
                             {"scale": "NOAA S", "S1": "10 pfu"}, {"peak_pfu": peak, "peak_time": peak_t.isoformat()}, [source],
                             _quality(protons, timedelta(minutes=5)), ["Geostationary measurement; polar and LEO exposure differs."],
                             GENERAL_IMPACTS["radiation"], official=True))
    return out


def detect_high_speed_wind(speed: Series, source: str, min_duration: timedelta = timedelta(hours=1)) -> list[Detection]:
    out = []
    for run in _runs(speed, lambda v: v >= 500.0, timedelta(minutes=10)):
        if run[-1][0] - run[0][0] < min_duration:
            continue
        peak_t, peak = max(run, key=lambda x: x[1])
        level = "high (≥700 km/s)" if peak >= 700 else "elevated (≥500 km/s)"
        out.append(Detection("elevated_solar_wind_speed", run[0][0], run[-1][0], level,
                             "Solar wind speed ≥500 km/s sustained ≥1 h (operational convention; not an official NOAA scale)",
                             {"elevated_km_s": 500, "high_km_s": 700, "min_duration_h": min_duration.total_seconds() / 3600},
                             {"peak_speed_km_s": peak, "peak_time": peak_t.isoformat()}, [source], _quality(speed, timedelta(minutes=1)),
                             ["Measured at L1, ~1 h upstream of Earth; speed alone does not determine geoeffectiveness (Bz matters)."],
                             GENERAL_IMPACTS["solar_wind"]))
    return out


def detect_southward_bz(bz: Series, source: str) -> list[Detection]:
    out = []
    for thr, dur, label in ((-10.0, timedelta(hours=3), "intense-storm driver (Bz ≤ −10 nT for ≥3 h)"),
                            (-5.0, timedelta(hours=2), "moderate-storm driver (Bz ≤ −5 nT for ≥2 h)")):
        for run in _runs(bz, lambda v, thr=thr: v <= thr, timedelta(minutes=10)):
            if run[-1][0] - run[0][0] < dur:
                continue
            if thr == -5.0 and any(d.start <= run[0][0] <= d.end for d in out):
                continue  # already covered by an intense interval
            low_t, low = min(run, key=lambda x: x[1])
            out.append(Detection("sustained_southward_bz", run[0][0], run[-1][0], label,
                                 "Gonzalez et al. (1994) interplanetary criteria for storm-driving southward IMF",
                                 {"bz_nT": thr, "min_duration_h": dur.total_seconds() / 3600},
                                 {"min_bz_nT": low, "min_time": low_t.isoformat(), "duration_h": round((run[-1][0] - run[0][0]).total_seconds() / 3600, 2)},
                                 [source], _quality(bz, timedelta(minutes=1)),
                                 ["Criteria are empirical associations with storm occurrence, not a guarantee of a storm.",
                                  "Gaps longer than 10 minutes split intervals (no interpolation)."], GENERAL_IMPACTS["geomagnetic"]))
    return out


def summarise_dst(dst: Series, source: str, status: str) -> dict[str, Any] | None:
    vals = [(t, v) for t, v in dst if v is not None]
    if not vals:
        return None
    t, v = min(vals, key=lambda x: x[1])
    return {"min_dst_nT": v, "min_hour_start": t.isoformat(), "category": dst_storm_category(v), "source": source, "index_status": status,
            "methodology": "Minimum hourly Dst; categories after Gonzalez et al. (1994)"}


def analyse(*, kp: Series = (), kp_source: str = "", kp_status: str = "realtime_estimate", xray: Series = (), xray_source: str = "",
            official_flares: list[dict] | None = None, protons: Series = (), protons_source: str = "", speed: Series = (),
            speed_source: str = "", bz: Series = (), bz_source: str = "", dst: Series = (), dst_source: str = "", dst_status: str = "",
            alerts: list[dict] | None = None) -> dict[str, Any]:
    detections: list[Detection] = []
    if kp:
        detections += detect_geomagnetic(kp, kp_source, kp_status)
    if xray or official_flares:
        detections += detect_radio_blackouts(xray, xray_source, official_flares)
    if protons:
        detections += detect_radiation_storms(protons, protons_source)
    if speed:
        detections += detect_high_speed_wind(speed, speed_source)
    if bz:
        detections += detect_southward_bz(bz, bz_source)
    inputs = {"kp": bool(kp), "xray": bool(xray) or official_flares is not None, "protons": bool(protons), "solar_wind_speed": bool(speed),
              "imf_bz": bool(bz), "dst": bool(dst), "alerts": alerts is not None}
    return {"engine": ENGINE_ID, "version": ENGINE_VERSION, "inputs_available": inputs,
            "inputs_missing": [k for k, v in inputs.items() if not v],
            "detections": [d.to_dict() for d in sorted(detections, key=lambda d: d.start)],
            "dst_summary": summarise_dst(dst, dst_source, dst_status) if dst else None,
            "official_alerts": alerts or [],
            "notes": ["The G, S and R scales measure different phenomena and are reported separately.",
                      "Impacts are general environmental assessments, not predictions for any specific asset.",
                      "No confidence percentages are produced; each detection lists its threshold and supporting values."]}
