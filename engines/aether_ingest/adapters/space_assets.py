"""CelesTrak (orbital elements) and NASA SDO (solar imagery) adapters."""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime

from ..net import ValidationFailed
from .base import Adapter, SourceInfo

CELESTRAK = "https://celestrak.org/NORAD/elements/gp.php"
GROUPS = ("stations", "visual", "weather", "noaa", "goes", "gps-ops", "galileo", "science", "resource", "geo", "active")


class CelesTrakAdapter(Adapter):
    info = SourceInfo(
        source_id="celestrak-gp", name="General perturbations element sets", provider="CelesTrak",
        dataset="GP data (OMM JSON)", underlying_system="US Space Force 18th/19th SDS tracking network element sets, redistributed by CelesTrak",
        licence="Free use; observe the CelesTrak usage policy", attribution="Orbital data: CelesTrak (celestrak.org)",
        commercial_use="Permitted with attribution; do not re-download unchanged data", domains=("celestrak.org",),
        docs_url="https://celestrak.org/NORAD/documentation/gp-data-formats.php", update_frequency="several times per day",
        latency="hours", resolution="per object", formats=("json", "csv", "xml", "kvn", "tle"), variables=(),
        probe_url=f"{CELESTRAK}?CATNR=25544&FORMAT=json",
        notes="The 'active' group is ~10,000 objects; Voyed only returns filtered, bounded subsets.",
    )

    async def _query(self, params: dict, ttl: float = 7200):
        text, retrieved, cached, stale = await self.http.request(self.info.source_id, CELESTRAK, params={**params, "FORMAT": "json"}, ttl_s=ttl, parse="text")
        url = CELESTRAK + "?" + "&".join(f"{k}={v}" for k, v in {**params, "FORMAT": "json"}.items())
        body = (text or "").strip()
        if body.lower().startswith("no gp data found"):       # CelesTrak's documented reply for an empty query
            return [], self.provenance(url, retrieved, cached).to_dict(), stale
        try:
            payload = json.loads(body)
        except ValueError:
            raise ValidationFailed(f"CelesTrak returned non-JSON content: {body[:80]!r}") from None
        if not isinstance(payload, list):
            raise ValidationFailed("CelesTrak returned an unexpected JSON structure")
        for rec in payload:
            if "NORAD_CAT_ID" not in rec or "EPOCH" not in rec:
                raise ValidationFailed("OMM record missing NORAD_CAT_ID/EPOCH")
        return payload, self.provenance(url, retrieved, cached).to_dict(), stale

    async def group(self, group: str):
        if group not in GROUPS:
            raise ValueError(f"group must be one of {GROUPS}")
        return await self._query({"GROUP": group})

    async def by_norad(self, norad_id: int):
        if not 0 < norad_id < 1_000_000_000:
            raise ValueError("invalid NORAD catalogue number")
        return await self._query({"CATNR": str(norad_id)})

    async def search_name(self, name: str):
        q = name.strip()
        if not re.fullmatch(r"[A-Za-z0-9 \-()/.]{2,40}", q):
            raise ValueError("name search: 2–40 letters, digits, spaces or -()/.")
        return await self._query({"NAME": q})


SDO_BASE = "https://sdo.gsfc.nasa.gov/assets/img/latest"
AIA_CHANNELS = {
    "0094": ("AIA 94 Å", "Fe XVIII", "~6 MK", "Hot flaring corona; flare loops."),
    "0131": ("AIA 131 Å", "Fe VIII / Fe XXI", "~0.4 MK and ~10 MK", "Flaring regions (hottest plasma) and transition region."),
    "0171": ("AIA 171 Å", "Fe IX", "~0.6 MK", "Quiet corona and upper transition region; coronal loops."),
    "0193": ("AIA 193 Å", "Fe XII / Fe XXIV", "~1.2 MK and ~20 MK", "Corona; coronal holes appear dark; hot flare plasma."),
    "0211": ("AIA 211 Å", "Fe XIV", "~2 MK", "Active-region corona."),
    "0304": ("AIA 304 Å", "He II", "~0.05 MK", "Chromosphere and transition region; filaments and prominences."),
    "0335": ("AIA 335 Å", "Fe XVI", "~2.5 MK", "Active-region corona."),
    "1600": ("AIA 1600 Å", "C IV + continuum", "~0.1 MK / ~5000 K", "Upper photosphere and transition region."),
    "1700": ("AIA 1700 Å", "continuum", "~5000 K", "Temperature minimum, photosphere."),
    "HMIB": ("HMI magnetogram", "Fe I 6173 Å (Zeeman)", "photosphere", "Line-of-sight photospheric magnetic field."),
    "HMIIC": ("HMI continuum (coloured)", "Fe I 6173 Å continuum", "photosphere", "Visible-light photosphere; sunspots."),
}
SIZES = (256, 512, 1024, 2048)


class SdoAdapter(Adapter):
    info = SourceInfo(
        source_id="nasa-sdo", name="SDO latest images", provider="NASA Goddard Space Flight Center (SDO mission)",
        dataset="AIA and HMI latest browse images (JPEG)", underlying_system="Solar Dynamics Observatory: AIA EUV/UV imagers and HMI",
        licence="NASA imagery — generally not copyrighted; follow SDO data rules and credit NASA/SDO and the AIA/HMI science teams",
        attribution="Courtesy of NASA/SDO and the AIA, EVE, and HMI science teams", commercial_use="Generally permitted with credit; NASA logo use restricted",
        domains=("sdo.gsfc.nasa.gov",), docs_url="https://sdo.gsfc.nasa.gov/data/", update_frequency="~15 min browse images",
        latency="minutes", resolution="up to 4096 px full disk", formats=("jpeg",), variables=(),
        probe_url=f"{SDO_BASE}/latest_256_0171.jpg",
        notes="Browse JPEGs are processed for display; they are not calibrated science data (use FITS/JSOC for quantitative work).",
    )

    async def latest(self, channel: str, size: int = 512) -> tuple[bytes, dict]:
        if channel not in AIA_CHANNELS:
            raise ValueError(f"channel must be one of {list(AIA_CHANNELS)}")
        if size not in SIZES:
            raise ValueError(f"size must be one of {SIZES}")
        url = f"{SDO_BASE}/latest_{size}_{channel}.jpg"
        raw, retrieved, cached, stale = await self.http.request(self.info.source_id, url, ttl_s=600, parse="raw")
        if not raw["content"][:3] == b"\xff\xd8\xff":
            raise ValidationFailed("SDO response is not a JPEG image")
        lm = raw["headers"].get("last-modified")
        file_time = parsedate_to_datetime(lm).astimezone(UTC).isoformat() if lm else None
        name, ion, temp, physics = AIA_CHANNELS[channel]
        meta = {"channel": channel, "instrument": name, "emission": ion, "characteristic_temperature": temp, "physical_significance": physics,
                "image_file_time": file_time, "image_size_px": size,
                "time_note": "Observation time is the file's Last-Modified time on the SDO server (the burned-in label on the image is authoritative); "
                             "it may lag the exposure by several minutes.",
                "provenance": self.provenance(url, retrieved, cached).to_dict(), "stale_error": stale}
        return raw["content"], meta


_ = datetime
