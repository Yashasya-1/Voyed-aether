"""Planetary K-index parsing and NOAA geomagnetic storm (G-scale) classification.

Methodology
-----------
NOAA SWPC publishes the G-scale in terms of Kp: G1 = Kp 5, G2 = Kp 6, G3 = Kp 7,
G4 = Kp 8 (including 9-), G5 = Kp 9. Kp is reported in thirds (e.g. 5- = 4.67,
5o = 5.00, 5+ = 5.33). Because the published scale places 9- (8.67) in G4, we
classify on the integer part of Kp (floor). Consequently 5- (4.67) is *not*
counted as G1. This convention is stated in every response so users can see it.

The SWPC real-time Kp is an *estimate* derived from a subset of ground
magnetometers; the definitive Kp is published later by GFZ Potsdam.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

G_SCALE_THRESHOLDS: tuple[tuple[int, str, str], ...] = (
    (9, "G5", "Extreme"),
    (8, "G4", "Severe"),
    (7, "G3", "Strong"),
    (6, "G2", "Moderate"),
    (5, "G1", "Minor"),
)

METHODOLOGY = (
    "NOAA G-scale from integer part of Kp: Kp≥5→G1, ≥6→G2, ≥7→G3, ≥8→G4, 9→G5 "
    "(9- is G4 per NOAA; 5- is therefore below G1)."
)
LIMITATIONS = (
    "SWPC real-time Kp is a provisional estimate; definitive values are published by GFZ Potsdam.",
    "Kp is a 3-hour planetary index and does not resolve regional or sub-3-hour variability.",
    "The G-scale describes storm intensity, not the impact on any specific asset.",
)


@dataclass(frozen=True)
class KpRecord:
    time_tag: datetime  # start of the 3-hour interval, UTC
    kp: float
    a_running: float | None = None
    station_count: int | None = None

    @property
    def g_scale(self) -> str | None:
        return classify_kp(self.kp)[0]


@dataclass
class KpParseResult:
    records: list[KpRecord] = field(default_factory=list)
    rejected: int = 0
    rejection_reasons: list[str] = field(default_factory=list)


def classify_kp(kp: float) -> tuple[str | None, str]:
    """Return (G-level or None, descriptive label)."""
    if kp is None or not math.isfinite(kp) or kp < 0 or kp > 9:
        raise ValueError(f"Kp out of physical range [0, 9]: {kp!r}")
    k = math.floor(kp + 1e-9)
    for threshold, level, label in G_SCALE_THRESHOLDS:
        if k >= threshold:
            return level, label
    return None, "Below storm level" if k >= 4 else "Quiet to unsettled"


def _parse_time(value: Any) -> datetime:
    s = str(value).strip().replace(" ", "T")
    s = s.removesuffix("Z")
    dt = datetime.fromisoformat(s.split(".")[0])
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _opt_float(v: Any) -> float | None:
    try:
        return None if v in (None, "") else float(v)
    except (TypeError, ValueError):
        return None


def parse_swpc_kp(payload: Any) -> KpParseResult:
    """Parse the SWPC `noaa-planetary-k-index.json` product.

    Accepts the current layout (list of objects with keys time_tag, Kp,
    a_running, station_count — verified 2026-12-02) and the legacy layout
    (list of lists whose first row is a header). Invalid rows are rejected and
    counted, never repaired or imputed.
    """
    result = KpParseResult()
    if not isinstance(payload, list) or not payload:
        raise ValueError("Unexpected Kp payload: expected a non-empty JSON array")

    rows: Iterable[dict[str, Any]]
    if isinstance(payload[0], dict):
        rows = payload
    elif isinstance(payload[0], list):
        header = [str(h).strip() for h in payload[0]]
        rows = (dict(zip(header, r, strict=False)) for r in payload[1:] if isinstance(r, list))
    else:
        raise ValueError("Unexpected Kp payload row type")

    seen: set[datetime] = set()
    for row in rows:
        try:
            kp_raw = row.get("Kp", row.get("kp"))
            kp = float(kp_raw)
            classify_kp(kp)  # range validation
            t = _parse_time(row["time_tag"])
            if t in seen:
                raise ValueError("duplicate time_tag")
            seen.add(t)
            sc = _opt_float(row.get("station_count"))
            result.records.append(KpRecord(t, kp, _opt_float(row.get("a_running")), int(sc) if sc is not None else None))
        except (KeyError, TypeError, ValueError) as exc:
            result.rejected += 1
            if len(result.rejection_reasons) < 10:
                result.rejection_reasons.append(str(exc))
    result.records.sort(key=lambda r: r.time_tag)
    return result


def summarise_kp(records: list[KpRecord], now: datetime | None = None) -> dict[str, Any]:
    """Summary statistics over the supplied (observed) records. No extrapolation."""
    if not records:
        return {"latest": None, "max_24h": None, "storm_intervals_24h": 0}
    now = now or datetime.now(UTC)
    latest = records[-1]
    last_24h = [r for r in records if (now - r.time_tag).total_seconds() <= 24 * 3600]
    max24 = max(last_24h, key=lambda r: r.kp) if last_24h else None
    g, label = classify_kp(latest.kp)
    return {
        "latest": {"time_tag": latest.time_tag.isoformat(), "kp": latest.kp, "g_scale": g, "label": label},
        "max_24h": None if max24 is None else {"time_tag": max24.time_tag.isoformat(), "kp": max24.kp, "g_scale": max24.g_scale},
        "storm_intervals_24h": sum(1 for r in last_24h if r.g_scale),
    }
