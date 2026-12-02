"""Historical geomagnetic indices: GFZ Potsdam Kp and WDC Kyoto Dst.

GFZ JSON (verified 2026-12-02): GET https://kp.gfz.de/app/json/?start=…Z&end=…Z&index=Kp[&status=def]
  → {"meta": …, "datetime": [...], "Kp": [...], "status": ["def" | "now", ...]}
Kyoto Dst monthly HTML (verified 2026-12-02 for 2024-05 provisional): a <pre> block; each day line is
  day (2 chars), then three groups of eight 4-character values separated by one space; 9999 = missing.
  Column h (1..24) is the hour ending at h UT.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta

from ..model import DataBundle, IndexStatus, Observation, ObservationKind
from ..net import UpstreamUnavailable, ValidationFailed
from .base import Adapter, SourceInfo, parse_time

GFZ = "https://kp.gfz.de/app/json/"
KYOTO = "https://wdc.kugi.kyoto-u.ac.jp"


class GfzKpAdapter(Adapter):
    info = SourceInfo(
        source_id="gfz-kp", name="Kp index (definitive and nowcast)", provider="GFZ German Research Centre for Geosciences, Potsdam",
        dataset="Geomagnetic Kp index since 1932", underlying_system="13 subauroral geomagnetic observatories; definitive Kp is the official index",
        licence="CC BY 4.0 (GFZ data policy) — verify citation requirements", attribution="Matzka et al. (2021), Kp index, GFZ Data Services, doi:10.5880/Kp.0001",
        commercial_use="Permitted under CC BY 4.0 with attribution", domains=("kp.gfz.de",), docs_url="https://kp.gfz.de/en/data",
        update_frequency="nowcast: ~hourly; definitive: monthly", latency="definitive values ~1 month", resolution="3-hourly, planetary",
        formats=("json",), variables=("kp_index",), probe_url=f"{GFZ}?start=2024-05-10T00:00:00Z&end=2024-05-10T06:00:00Z&index=Kp",
    )

    async def kp(self, start: datetime, end: datetime, definitive_only: bool = False) -> DataBundle:
        if end <= start or (end - start) > timedelta(days=366):
            raise ValueError("period must be positive and at most 366 days")
        params = {"start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"), "index": "Kp"}
        if definitive_only:
            params["status"] = "def"
        payload, retrieved, cached, stale = await self.http.request(self.info.source_id, GFZ, params=params, ttl_s=6 * 3600)
        if not isinstance(payload, dict) or "datetime" not in payload or "Kp" not in payload:
            raise ValidationFailed("unexpected GFZ payload (expected datetime and Kp arrays)")
        times, values, status = payload["datetime"], payload["Kp"], payload.get("status") or ["?"] * len(payload["datetime"])
        if not (len(times) == len(values) == len(status)):
            raise ValidationFailed("GFZ arrays have different lengths")
        obs, rejected = [], 0
        for t, v, s in zip(times, values, status, strict=True):
            try:
                kp = float(v)
                if not 0 <= kp <= 9:
                    raise ValueError
                obs.append(Observation(self.info.source_id, "kp_index", kp, "1", parse_time(t), ObservationKind.DERIVED_INDEX,
                                       IndexStatus.DEFINITIVE if s == "def" else IndexStatus.PROVISIONAL,
                                       platform="GFZ Kp (13 observatories)", extra={"gfz_status": s, "interval_hours": 3}))
            except (TypeError, ValueError):
                rejected += 1
        url = GFZ + "?" + "&".join(f"{k}={v}" for k, v in params.items())
        b = DataBundle(obs, self.provenance(url, retrieved, cached), rejected_records=rejected)
        if stale:
            b.warnings.append(f"GFZ refresh failed ({stale}); serving cached values.")
        return b


GFZ_INDICES = {"Ap": ("ap_daily", "1"), "ap": ("ap_3h", "1"), "Fobs": ("f107_observed", "sfu"), "Fadj": ("f107_adjusted", "sfu"), "SN": ("sunspot_number", "1")}


async def gfz_index(adapter: GfzKpAdapter, start: datetime, end: datetime, index: str) -> list[tuple[datetime, float | None]]:
    """Other GFZ indices served by the same API (daily Ap, 3-hourly ap, F10.7 observed/adjusted, sunspot number).
    Values outside physical ranges are rejected (None). Used for NRLMSIS drivers."""
    if index not in GFZ_INDICES:
        raise ValueError(f"index must be one of {list(GFZ_INDICES)}")
    if end <= start or (end - start) > timedelta(days=400):
        raise ValueError("period must be positive and at most 400 days")
    params = {"start": start.strftime("%Y-%m-%dT%H:%M:%SZ"), "end": end.strftime("%Y-%m-%dT%H:%M:%SZ"), "index": index}
    payload, _, _, _ = await adapter.http.request(adapter.info.source_id, GFZ, params=params, ttl_s=6 * 3600)
    if not isinstance(payload, dict) or "datetime" not in payload or index not in payload:
        raise ValidationFailed(f"unexpected GFZ payload for index {index}")
    lo, hi = (0, 400) if index in ("Ap", "ap") else (0, 1000)
    out = []
    for t, v in zip(payload["datetime"], payload[index], strict=False):
        try:
            x = float(v)
            out.append((parse_time(t), x if lo <= x <= hi else None))
        except (TypeError, ValueError):
            out.append((parse_time(t), None))
    return out


def parse_kyoto_dst(html: str, year: int, month: int) -> tuple[list[tuple[datetime, int | None]], str]:
    """Parse a WDC Kyoto monthly Dst page. Returns ([(hour_start_utc, value|None)], status_word)."""
    head = html.upper()
    status = "FINAL" if "(FINAL)" in head or "FINAL DST" in head else "PROVISIONAL" if "PROVISIONAL" in head else "REAL-TIME" if ("REAL" in head and "TIME" in head) else "UNKNOWN"
    rows: list[tuple[datetime, int | None]] = []
    for line in html.splitlines():
        m = re.match(r"^\s?(\d{1,2})\s", line)
        if not m or len(line.rstrip()) < 40:
            continue
        day = int(m.group(1))
        body = line[2:].rstrip("\n")
        groups = [body[1:33], body[34:66], body[67:99]]
        vals: list[str] = []
        for g in groups:
            vals += [g[i:i + 4] for i in range(0, 32, 4)]
        if len(vals) != 24 or not all(re.fullmatch(r"\s*-?\d*\s*", v) for v in vals):
            continue
        try:
            base = datetime(year, month, day, tzinfo=UTC)
        except ValueError:
            continue
        for h, v in enumerate(vals):
            v = v.strip()
            num = None if v in ("", "9999") else int(v)
            rows.append((base + timedelta(hours=h), num))
    if not rows:
        raise ValidationFailed("no Dst rows found in Kyoto page")
    return rows, status


class KyotoDstAdapter(Adapter):
    info = SourceInfo(
        source_id="wdc-kyoto-dst", name="Dst index", provider="World Data Center for Geomagnetism, Kyoto",
        dataset="Hourly equatorial Dst (final / provisional / real-time)", underlying_system="Four low-latitude magnetometer stations (Hermanus, Kakioka, Honolulu, San Juan)",
        licence="WDC Kyoto data policy — free for scientific use; check terms before commercial redistribution",
        attribution="Nose, M., Iyemori, T., Sugiura, M., Kamei, T. (2015), Geomagnetic Dst index, doi:10.17593/14515-74000",
        commercial_use="Review WDC Kyoto terms before commercial redistribution", domains=("wdc.kugi.kyoto-u.ac.jp",),
        docs_url="https://wdc.kugi.kyoto-u.ac.jp/dstdir/", update_frequency="hourly (real-time)", latency="real-time ~1 h; provisional months; final years",
        resolution="hourly, global", formats=("html (fixed-width text)",), variables=("dst_index",),
        probe_url=f"{KYOTO}/dst_provisional/202405/index.html",
    )

    async def month(self, year: int, month: int) -> DataBundle:
        ym = f"{year:04d}{month:02d}"
        last_err = None
        for folder, status in (("dst_final", IndexStatus.DEFINITIVE), ("dst_provisional", IndexStatus.PROVISIONAL), ("dst_realtime", IndexStatus.REALTIME_ESTIMATE)):
            url = f"{KYOTO}/{folder}/{ym}/index.html"
            try:
                html, retrieved, cached, stale = await self.http.request(self.info.source_id, url, ttl_s=3600, parse="text", serve_stale=False)
            except UpstreamUnavailable as exc:
                last_err = exc
                continue
            rows, word = parse_kyoto_dst(html, year, month)
            obs = [Observation(self.info.source_id, "dst_index", None if v is None else float(v), "nT", t, ObservationKind.DERIVED_INDEX, status,
                               platform="WDC Kyoto Dst", extra={"interval": "hour starting at time", "page_status": word}) for t, v in rows]
            return DataBundle(obs, self.provenance(url, retrieved, cached, dataset=f"Dst {folder.split('_')[1]} {ym}"))
        raise UpstreamUnavailable(f"Dst for {ym} not available from Kyoto: {last_err}")
