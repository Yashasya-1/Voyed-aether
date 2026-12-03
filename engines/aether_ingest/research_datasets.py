"""Retrieval of research datasets used for Phase 4 training and validation (synchronous; batch scripts only).

Sen1Floods11 (Bonafilia et al. 2020, CVPR Workshops) — CC BY 4.0
  * Official sample chip (Spain_7370579) in the authors' GitHub repository (raw.githubusercontent.com).
  * Full hand-labelled set in the public Google Cloud Storage bucket ``sen1floods11`` (v1.1), listed with
    the GCS JSON API so every object's MD5 is verified after download.

Files are cached on disk; nothing is modified. Integrity failures raise.
"""

from __future__ import annotations

import base64
import hashlib
from pathlib import Path
from typing import Any

import httpx

S1F11_REPO_RAW = "https://raw.githubusercontent.com/cloudtostreet/Sen1Floods11/master"
S1F11_SAMPLE = {
    "s1": "sample/S1/Spain_7370579_S1Hand.tif",
    "s2": "sample/S2/Spain_7370579_S2Hand.tif",
    "label": "sample/Labels/Spain_7370579_LabelHand.tif",
    "metadata": "Sen1Floods11_Metadata.geojson",
}
# SHA-256 of the sample files as retrieved on 2026-12-02 (recorded so later runs detect any change upstream).
S1F11_SAMPLE_SHA256 = {
    "s1": "6c24bf791372da5e93450195eac8d676a7ef917884dfb479dafe4a565543b19a",
    "s2": "16e997e6a7159fa11160faf00591da763eb37ac82faf806f7fe733991944a048",
    "label": "b81224e01540b262faffd82cb42762c3c77df2ba084a5fb82d49bae421dd12d4",
}
GCS_BUCKET = "sen1floods11"
GCS_LIST = f"https://storage.googleapis.com/storage/v1/b/{GCS_BUCKET}/o"
GCS_OBJ = f"https://storage.googleapis.com/{GCS_BUCKET}/"
HAND_PREFIX = "v1.1/data/flood_events/HandLabeled/"
LAYERS = ("S1Hand", "LabelHand", "JRCWaterHand", "S2Hand")
UA = {"User-Agent": "VoyedAether-research/0.4 (+https://github.com)"}


class IntegrityError(RuntimeError):
    pass


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 20):
            h.update(b)
    return h.hexdigest()


def fetch_sample(dest: str | Path, timeout: float = 120.0) -> dict[str, Path]:
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = {}
    with httpx.Client(timeout=timeout, headers=UA, follow_redirects=True) as c:
        for key, rel in S1F11_SAMPLE.items():
            p = dest / Path(rel).name
            if not p.exists():
                r = c.get(f"{S1F11_REPO_RAW}/{rel}")
                r.raise_for_status()
                p.write_bytes(r.content)
            if key in S1F11_SAMPLE_SHA256 and _sha256(p) != S1F11_SAMPLE_SHA256[key]:
                raise IntegrityError(f"{p.name} differs from the recorded SHA-256 — upstream changed or download corrupted")
            out[key] = p
    return out


def list_layer(layer: str, timeout: float = 60.0) -> list[dict[str, Any]]:
    if layer not in LAYERS:
        raise ValueError(f"layer must be one of {LAYERS}")
    items, token = [], None
    with httpx.Client(timeout=timeout, headers=UA) as c:
        while True:
            params = {"prefix": f"{HAND_PREFIX}{layer}/", "fields": "items(name,size,md5Hash),nextPageToken", "maxResults": 1000}
            if token:
                params["pageToken"] = token
            r = c.get(GCS_LIST, params=params)
            r.raise_for_status()
            body = r.json()
            items += [i for i in body.get("items", []) if i["name"].endswith(".tif")]
            token = body.get("nextPageToken")
            if not token:
                return items


def download(objects: list[dict[str, Any]], dest: str | Path, timeout: float = 120.0) -> list[Path]:
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    with httpx.Client(timeout=timeout, headers=UA) as c:
        for o in objects:
            p = dest / Path(o["name"]).name
            if not p.exists() or p.stat().st_size != int(o["size"]):
                r = c.get(GCS_OBJ + o["name"])
                r.raise_for_status()
                p.write_bytes(r.content)
            md5 = base64.b64encode(hashlib.md5(p.read_bytes()).digest()).decode()  # noqa: S324 — integrity check against GCS md5Hash
            if md5 != o["md5Hash"]:
                p.unlink()
                raise IntegrityError(f"MD5 mismatch for {o['name']}")
            out.append(p)
    return out


# ============================================================================ NOAA ISD-Lite station observations
# NCEI retired direct ISD-Lite downloads in 2025 (301 → NOAA Open Data Dissemination on AWS); ISD is superseded with no
# update after 2025-08-24. The NODD bucket is tried first, the historic NCEI path is kept as a fallback.
ISD_HISTORY_URLS = ("https://noaa-isd-pds.s3.amazonaws.com/isd-history.csv", "https://www.ncei.noaa.gov/pub/data/noaa/isd-history.csv")
ISD_LITE_URLS = ("https://noaa-isd-pds.s3.amazonaws.com/isd-lite/data/{year}/{usaf}-{wban}-{year}.gz",
                 "https://www.ncei.noaa.gov/pub/data/noaa/isd-lite/{year}/{usaf}-{wban}-{year}.gz")
ISD_HISTORY = ISD_HISTORY_URLS[0]
ISD_LITE = ISD_LITE_URLS[0]


def _get_first(c: httpx.Client, urls: tuple[str, ...]) -> httpx.Response | None:
    """GET the first URL that answers 200; None if every mirror says 404. Other errors are raised from the last mirror."""
    last: Exception | None = None
    for u in urls:
        try:
            r = c.get(u)
        except httpx.HTTPError as e:
            last = e
            continue
        if r.status_code == 200:
            return r
        if r.status_code == 404:
            continue
        last = httpx.HTTPStatusError(f"{r.status_code} for {u}", request=r.request, response=r)
    if last:
        raise last
    return None


def isd_station(icao: str, timeout: float = 60.0) -> dict[str, Any]:
    """Look up a station in the ISD station history by ICAO identifier (no hard-coded station numbers)."""
    import csv as _csv
    import io as _io
    with httpx.Client(timeout=timeout, headers=UA) as c:
        r = _get_first(c, ISD_HISTORY_URLS)
    if r is None:
        raise LookupError("ISD station history not found on any mirror")
    rows = [x for x in _csv.DictReader(_io.StringIO(r.text)) if x.get("ICAO", "").strip() == icao]
    if not rows:
        raise LookupError(f"ICAO {icao} not in ISD history")
    rows.sort(key=lambda x: x.get("END", ""), reverse=True)
    x = rows[0]
    return {"icao": icao, "usaf": x["USAF"], "wban": x["WBAN"], "name": x["STATION NAME"].strip(), "lat": float(x["LAT"]), "lon": float(x["LON"]),
            "elev_m": float(x["ELEV(M)"]) if x["ELEV(M)"].strip() else None, "begin": x["BEGIN"], "end": x["END"]}


def isd_lite(usaf: str, wban: str, year: int, timeout: float = 60.0) -> list[dict[str, Any]]:
    """Hourly ISD-Lite records (NOAA NCEI; derived from ISD with QC). Missing values (−9999) → None."""
    import gzip
    from datetime import UTC, datetime
    with httpx.Client(timeout=timeout, headers=UA) as c:
        r = _get_first(c, tuple(u.format(year=year, usaf=usaf, wban=wban) for u in ISD_LITE_URLS))
    if r is None:
        return []
    out = []
    for line in gzip.decompress(r.content).decode().splitlines():
        f = line.split()
        if len(f) < 12:
            continue
        v = [None if x == "-9999" else int(x) for x in f[4:12]]
        out.append({"time": datetime(int(f[0]), int(f[1]), int(f[2]), int(f[3]), tzinfo=UTC),
                    "air_temperature_c": None if v[0] is None else v[0] / 10, "dew_point_c": None if v[1] is None else v[1] / 10,
                    "slp_hpa": None if v[2] is None else v[2] / 10, "wind_dir_deg": v[3], "wind_speed_ms": None if v[4] is None else v[4] / 10,
                    "precip_1h_mm": None if v[6] is None or v[6] < 0 else v[6] / 10, "precip_6h_mm": None if v[7] is None or v[7] < 0 else v[7] / 10})
    return out


# ============================================================================ Open-Meteo archived forecasts
OM_PREVIOUS_RUNS = "https://previous-runs-api.open-meteo.com/v1/forecast"


def om_previous_runs(lat: float, lon: float, start: str, end: str, variable: str = "temperature_2m", days: tuple[int, ...] = (1, 2, 3),
                     model: str = "gfs_seamless", timeout: float = 120.0) -> dict[str, Any]:
    """Archived NWP forecasts by lead day: ``<var>`` (most recent run, lead 0–23 h) and ``<var>_previous_dayN``
    (run issued N days earlier). Only information available at issue time is contained in each column."""
    cols = [variable] + [f"{variable}_previous_day{d}" for d in days]
    params = {"latitude": lat, "longitude": lon, "start_date": start, "end_date": end, "hourly": ",".join(cols), "models": model, "timezone": "GMT"}
    with httpx.Client(timeout=timeout, headers=UA) as c:
        r = c.get(OM_PREVIOUS_RUNS, params=params)
        r.raise_for_status()
        body = r.json()
    h = body.get("hourly") or {}
    if "time" not in h:
        raise ValueError(body.get("reason") or "no hourly block")
    return {"time": h["time"], "columns": {k: h.get(k) for k in cols}, "model": model, "grid_lat": body.get("latitude"), "grid_lon": body.get("longitude"),
            "grid_elevation": body.get("elevation"), "url": OM_PREVIOUS_RUNS, "params": params,
            "licence": "Open-Meteo data CC BY 4.0; free API non-commercial"}
