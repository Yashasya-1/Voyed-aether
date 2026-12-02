"""NOAA Space Weather Prediction Center (SWPC) adapter.

Formats verified 2026-12-02 against live responses:
  products/noaa-planetary-k-index.json          [{time_tag, Kp, a_running, station_count}]
  products/noaa-planetary-k-index-forecast.json [{time_tag, kp, observed: observed|estimated|predicted, noaa_scale}]
  json/rtsw/rtsw_wind_1m.json   [{time_tag, active, source, proton_speed, proton_temperature, proton_density, ..., overall_quality}]
  json/rtsw/rtsw_mag_1m.json    [{time_tag, active, source, bt, bx_gsm, by_gsm, bz_gsm, ..., overall_quality}]
  json/goes/primary/xrays-1-day.json            [{time_tag, satellite, flux, observed_flux, electron_correction, electron_contaminaton, energy}]
  json/goes/primary/integral-protons-1-day.json [{time_tag, satellite, flux, energy: ">=10 MeV" …}]
  json/goes/primary/xray-flares-7-day.json      [{begin_time, begin_class, max_time, max_class, max_xrlong, end_time, end_class, satellite, …}]
  products/alerts.json                          [{product_id, issue_datetime, message}]
  products/noaa-scales.json                     {"0": {DateStamp, TimeStamp, R:{Scale,Text,…}, S:{…}, G:{…}}, "1": … }
"""

from __future__ import annotations

import re
from datetime import UTC, datetime, timedelta
from typing import Any

from ..model import DataBundle, IndexStatus, Observation, ObservationKind
from ..net import ValidationFailed
from .base import Adapter, SourceInfo, parse_time

BASE = "https://services.swpc.noaa.gov"


class SwpcAdapter(Adapter):
    info = SourceInfo(
        source_id="noaa-swpc", name="NOAA SWPC real-time space weather products", provider="NOAA Space Weather Prediction Center",
        dataset="SWPC JSON products",
        underlying_system="Kp: NOAA estimate from a real-time subset of ground magnetometers. Solar wind/IMF: L1 monitors "
                          "(source field e.g. SOLAR1, ACE; 'active' marks the operational spacecraft). X-ray/protons: GOES-R series primary satellite.",
        licence="US Government work — public domain in the US", attribution="Data: NOAA Space Weather Prediction Center",
        commercial_use="Permitted; attribute NOAA SWPC", domains=("services.swpc.noaa.gov",),
        docs_url="https://www.swpc.noaa.gov/products-and-data", update_frequency="1 min (solar wind, GOES) to 3 h (Kp)",
        latency="minutes", resolution="global indices / L1 point / geostationary", formats=("json",),
        variables=("kp_index", "solar_wind_speed", "proton_density", "proton_temperature", "imf_bt", "imf_bz_gsm",
                   "xray_flux_long", "xray_flux_short", "proton_flux_ge10mev"),
        probe_url=f"{BASE}/products/noaa-planetary-k-index.json",
    )

    async def _get(self, path: str, ttl: float):
        url = f"{BASE}/{path}"
        payload, retrieved, cached, stale_err = await self.http.request(self.info.source_id, url, ttl_s=ttl)
        return url, payload, retrieved, cached, stale_err

    @staticmethod
    def _rows(payload: Any) -> list[dict]:
        if not isinstance(payload, list) or not payload:
            raise ValidationFailed("expected a non-empty JSON array")
        if isinstance(payload[0], dict):
            return payload
        if isinstance(payload[0], list):  # legacy header-row layout
            header = [str(h) for h in payload[0]]
            return [dict(zip(header, r, strict=False)) for r in payload[1:] if isinstance(r, list)]
        raise ValidationFailed("unexpected row type")

    def _bundle(self, obs, url, retrieved, cached, stale_err, rejected, stale_after, dataset, extra_warn=()):
        b = DataBundle(obs, self.provenance(url, retrieved, cached, dataset=dataset), rejected_records=rejected, stale_after_hours=stale_after)
        if stale_err:
            b.warnings.append(f"Upstream refresh failed ({stale_err}); serving last successful retrieval from {retrieved.isoformat()}.")
        if rejected:
            b.warnings.append(f"{rejected} record(s) failed validation and were excluded (not repaired).")
        b.warnings.extend(extra_warn)
        return b

    # ------------------------------------------------------------------ Kp
    async def kp(self) -> DataBundle:
        url, payload, retrieved, cached, stale = await self._get("products/noaa-planetary-k-index.json", 900)
        obs, rejected = [], 0
        for r in self._rows(payload):
            try:
                kp = float(r.get("Kp", r.get("kp")))
                if not 0 <= kp <= 9:
                    raise ValueError
                obs.append(Observation("noaa-swpc", "kp_index", kp, "1", parse_time(r["time_tag"]), ObservationKind.DERIVED_INDEX,
                                       IndexStatus.REALTIME_ESTIMATE, platform="NOAA real-time magnetometer network",
                                       extra={"interval_hours": 3, "station_count": r.get("station_count")}))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, 6.0, "Planetary K-index (estimated)")

    async def kp_forecast(self) -> DataBundle:
        url, payload, retrieved, cached, stale = await self._get("products/noaa-planetary-k-index-forecast.json", 1800)
        obs, rejected = [], 0
        for r in self._rows(payload):
            try:
                kp = float(r["kp"])
                tag = str(r.get("observed", "")).lower()
                kind, status = {
                    "observed": (ObservationKind.DERIVED_INDEX, IndexStatus.REALTIME_ESTIMATE),
                    "estimated": (ObservationKind.DERIVED_INDEX, IndexStatus.REALTIME_ESTIMATE),
                    "predicted": (ObservationKind.FORECAST, IndexStatus.NOT_APPLICABLE),
                }[tag]
                obs.append(Observation("noaa-swpc", "kp_index", kp, "1", parse_time(r["time_tag"]), kind, status,
                                       platform="SWPC forecasters" if kind == ObservationKind.FORECAST else "NOAA magnetometer network",
                                       extra={"swpc_label": tag, "noaa_scale": r.get("noaa_scale")}))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, None, "3-day Kp forecast")

    # ------------------------------------------------------------------ solar wind & IMF (L1)
    async def solar_wind(self, hours: int = 24) -> DataBundle:
        url, payload, retrieved, cached, stale = await self._get("json/rtsw/rtsw_wind_1m.json", 120)
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        obs, rejected = [], 0
        for r in self._rows(payload):
            if r.get("active") is not True:
                continue  # only the spacecraft SWPC designates as operational
            try:
                t = parse_time(r["time_tag"])
                if t < cutoff:
                    continue
                q = str(r.get("overall_quality"))
                src = str(r.get("source"))
                for var, key, unit in (("solar_wind_speed", "proton_speed", "km/s"), ("proton_density", "proton_density", "cm-3"),
                                       ("proton_temperature", "proton_temperature", "K")):
                    v = r.get(key)
                    obs.append(Observation("noaa-swpc", var, None if v is None else float(v), unit, t, ObservationKind.DIRECT_OBSERVATION,
                                           platform=f"{src} (L1)", quality=q))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, 0.5, "Real-time solar wind plasma (1-min)")

    async def imf(self, hours: int = 24) -> DataBundle:
        url, payload, retrieved, cached, stale = await self._get("json/rtsw/rtsw_mag_1m.json", 120)
        cutoff = datetime.now(UTC) - timedelta(hours=hours)
        obs, rejected = [], 0
        for r in self._rows(payload):
            if r.get("active") is not True:
                continue
            try:
                t = parse_time(r["time_tag"])
                if t < cutoff:
                    continue
                q, src = str(r.get("overall_quality")), str(r.get("source"))
                for var, key in (("imf_bt", "bt"), ("imf_bz_gsm", "bz_gsm")):
                    v = r.get(key)
                    obs.append(Observation("noaa-swpc", var, None if v is None else float(v), "nT", t, ObservationKind.DIRECT_OBSERVATION,
                                           platform=f"{src} (L1)", quality=q))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, 0.5, "Real-time IMF (1-min)")

    # ------------------------------------------------------------------ GOES X-ray & protons
    async def xray(self, days: int = 1) -> DataBundle:
        path = "json/goes/primary/xrays-7-day.json" if days > 1 else "json/goes/primary/xrays-1-day.json"
        url, payload, retrieved, cached, stale = await self._get(path, 120)
        obs, rejected = [], 0
        for r in self._rows(payload):
            try:
                var = {"0.1-0.8nm": "xray_flux_long", "0.05-0.4nm": "xray_flux_short"}[str(r["energy"])]
                flux = float(r["flux"])
                if flux <= 0:
                    raise ValueError("non-positive flux")
                obs.append(Observation("noaa-swpc", var, flux, "W/m2", parse_time(r["time_tag"]), ObservationKind.DIRECT_OBSERVATION,
                                       platform=f"GOES-{r.get('satellite')} XRS",
                                       quality="electron_contamination" if r.get("electron_contaminaton") else None))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, 0.5, "GOES X-ray flux (1-min)")

    async def protons(self) -> DataBundle:
        url, payload, retrieved, cached, stale = await self._get("json/goes/primary/integral-protons-1-day.json", 300)
        obs, rejected = [], 0
        for r in self._rows(payload):
            if str(r.get("energy")) != ">=10 MeV":
                continue
            try:
                obs.append(Observation("noaa-swpc", "proton_flux_ge10mev", float(r["flux"]), "pfu", parse_time(r["time_tag"]),
                                       ObservationKind.DIRECT_OBSERVATION, platform=f"GOES-{r.get('satellite')} SGPS"))
            except (KeyError, TypeError, ValueError):
                rejected += 1
        return self._bundle(obs, url, retrieved, cached, stale, rejected, 1.0, "GOES integral proton flux >=10 MeV (5-min)")

    async def flares(self) -> tuple[list[dict], dict]:
        url, payload, retrieved, cached, stale = await self._get("json/goes/primary/xray-flares-7-day.json", 600)
        events = []
        for r in self._rows(payload):
            try:
                events.append({"begin_time": parse_time(r["begin_time"]).isoformat(), "max_time": parse_time(r["max_time"]).isoformat(),
                               "end_time": parse_time(r["end_time"]).isoformat() if r.get("end_time") else None,
                               "max_class": str(r["max_class"]), "max_xrlong_w_m2": float(r["max_xrlong"]),
                               "satellite": r.get("satellite"), "source": "NOAA SWPC GOES flare list (official event list)"})
            except (KeyError, TypeError, ValueError):
                continue
        return events, self.provenance(url, retrieved, cached, dataset="GOES X-ray flare events (7-day)").to_dict()

    # ------------------------------------------------------------------ alerts & scales
    async def alerts(self, limit: int = 50) -> tuple[list[dict], dict]:
        url, payload, retrieved, cached, stale = await self._get("products/alerts.json", 300)
        out = []
        for r in self._rows(payload)[:limit]:
            msg = str(r.get("message", ""))
            title = next((ln.strip() for ln in msg.splitlines() if re.match(r"^(ALERT|WARNING|WATCH|SUMMARY|CANCEL|EXTENDED)", ln.strip())), "")
            out.append({"product_id": r.get("product_id"), "issued_at": parse_time(r["issue_datetime"]).isoformat(),
                        "title": title, "message": msg})
        return out, self.provenance(url, retrieved, cached, dataset="SWPC alerts, watches and warnings").to_dict()

    async def scales(self) -> tuple[dict, dict]:
        url, payload, retrieved, cached, stale = await self._get("products/noaa-scales.json", 300)
        if not isinstance(payload, dict) or "0" not in payload:
            raise ValidationFailed("unexpected noaa-scales payload")
        cur = payload["0"]

        def lvl(x):
            s = (x or {}).get("Scale")
            return None if s in (None, "") else int(s)
        current = {"as_of": f"{cur.get('DateStamp')}T{cur.get('TimeStamp')}Z", "R": lvl(cur.get("R")), "S": lvl(cur.get("S")), "G": lvl(cur.get("G")),
                   "note": "Official NOAA SWPC current scale levels (0 = none)."}
        return current, self.provenance(url, retrieved, cached, dataset="NOAA space weather scales (current)").to_dict()
