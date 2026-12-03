#!/usr/bin/env python3
"""Voyed Aether — scientific endpoint connectivity diagnostic.

Checks every endpoint the platform uses: DNS/TLS/HTTP reachability, status code, latency, payload type and a
minimal format check. Credential-gated endpoints are reported as SKIPPED unless the credential is set in the
environment (values are never printed).

Usage:
  python scripts/check_connectivity.py                 # table on stdout
  python scripts/check_connectivity.py --json out.json # also write a machine-readable report
Exit code: 0 if every required endpoint is OK, 1 otherwise.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import UTC, datetime

import httpx

FIRMS_KEY = os.environ.get("FIRMS_MAP_KEY")


def is_json_list(r):
    return isinstance(r.json(), list) and len(r.json()) > 0


def is_json_obj(r):
    return isinstance(r.json(), dict)


def is_jpeg(r):
    return r.content[:3] == b"\xff\xd8\xff"


def has(text):
    return lambda r: text in r.text


CHECKS = [
    # (provider, purpose, url, method, body, validator, required, credential)
    ("NOAA SWPC", "Kp (estimated)", "https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "Kp forecast", "https://services.swpc.noaa.gov/products/noaa-planetary-k-index-forecast.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "Solar wind plasma (L1, 1-min)", "https://services.swpc.noaa.gov/json/rtsw/rtsw_wind_1m.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "IMF (L1, 1-min)", "https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "GOES X-ray flux", "https://services.swpc.noaa.gov/json/goes/primary/xrays-1-day.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "GOES protons", "https://services.swpc.noaa.gov/json/goes/primary/integral-protons-1-day.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "GOES flare list", "https://services.swpc.noaa.gov/json/goes/primary/xray-flares-7-day.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "Alerts", "https://services.swpc.noaa.gov/products/alerts.json", "GET", None, is_json_list, True, None),
    ("NOAA SWPC", "NOAA scales", "https://services.swpc.noaa.gov/products/noaa-scales.json", "GET", None, is_json_obj, True, None),
    ("GFZ Potsdam", "Definitive Kp (May 2024)", "https://kp.gfz.de/app/json/?start=2024-05-10T00:00:00Z&end=2024-05-12T21:00:00Z&index=Kp", "GET", None, is_json_obj, True, None),
    ("WDC Kyoto", "Dst provisional (May 2024)", "https://wdc.kugi.kyoto-u.ac.jp/dst_provisional/202405/index.html", "GET", None, has("Dst"), True, None),
    ("NASA SDO", "AIA 171 latest image", "https://sdo.gsfc.nasa.gov/assets/img/latest/latest_256_0171.jpg", "GET", None, is_jpeg, True, None),
    ("CelesTrak", "ISS elements (OMM)", "https://celestrak.org/NORAD/elements/gp.php?CATNR=25544&FORMAT=json", "GET", None, is_json_list, True, None),
    ("Open-Meteo", "Forecast (Jabalpur)", "https://api.open-meteo.com/v1/forecast?latitude=23.18&longitude=79.99&current=temperature_2m", "GET", None, is_json_obj, True, None),
    ("Open-Meteo", "GFS endpoint", "https://api.open-meteo.com/v1/gfs?latitude=23.18&longitude=79.99&hourly=temperature_2m&forecast_days=1", "GET", None, is_json_obj, True, None),
    ("Open-Meteo", "Geocoding (place search)", "https://geocoding-api.open-meteo.com/v1/search?name=Jabalpur&count=1", "GET", None, is_json_obj, True, None),
    ("Open-Meteo", "ERA5 archive", "https://archive-api.open-meteo.com/v1/archive?latitude=28.6&longitude=77.2&start_date=2024-05-25&end_date=2024-05-26&daily=temperature_2m_max", "GET", None, is_json_obj, True, None),
    ("NASA POWER", "Daily point", "https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M&community=RE&longitude=77.2&latitude=28.6&start=20240525&end=20240526&format=JSON", "GET", None, is_json_obj, True, None),
    ("Element 84", "Sentinel-2 STAC collection", "https://earth-search.aws.element84.com/v1/collections/sentinel-2-l2a", "GET", None, is_json_obj, True, None),
    ("AWS Open Data", "Sentinel-2 COG bucket", "https://sentinel-cogs.s3.us-west-2.amazonaws.com/", "GET", None, lambda r: r.status_code < 500, True, None),
    ("Open-Meteo", "Previous Runs (archived forecasts, ATM-001)", "https://previous-runs-api.open-meteo.com/v1/forecast?latitude=28.6&longitude=77.2&start_date=2024-05-25&end_date=2024-05-25&hourly=temperature_2m,temperature_2m_previous_day1", "GET", None, is_json_obj, True, None),
    ("NOAA NODD (AWS)", "ISD-Lite station observations (ATM-001)", "https://noaa-isd-pds.s3.amazonaws.com/?list-type=2&prefix=isd-lite/data/2024/421810&max-keys=1", "GET", None, has("421810-99999-2024.gz"), True, None),
    ("Google Cloud Storage", "Sen1Floods11 bucket (FLD-001)", "https://storage.googleapis.com/storage/v1/b/sen1floods11/o?prefix=v1.1/catalog&maxResults=1", "GET", None, is_json_obj, True, None),
    ("Planetary Computer", "SAS token: sentinel-1-rtc (FLD-001 operational input)", "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel-1-rtc", "GET", None, has("token"), True, None),
    ("Planetary Computer", "STAC: MODIS active fire / burned area (FIR-001 validation)", "https://planetarycomputer.microsoft.com/api/stac/v1/collections/modis-64A1-061", "GET", None, is_json_obj, True, None),
    ("NASA FIRMS", "Active fire area API", None, "GET", None, has("latitude"), False, "FIRMS_MAP_KEY"),
    ("NASA Earthdata", "Login service (GPM/MODIS)", "https://urs.earthdata.nasa.gov/", "GET", None, lambda r: r.status_code < 500, False, None),
]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", help="write JSON report to this path")
    ap.add_argument("--timeout", type=float, default=20.0)
    args = ap.parse_args()
    results = []
    with httpx.Client(timeout=args.timeout, follow_redirects=True, headers={"User-Agent": "VoyedAether-connectivity-check/0.2"}) as client:
        for provider, purpose, url, method, body, validate, required, cred in CHECKS:
            row = {"provider": provider, "purpose": purpose, "required": required, "domain": None, "status": None,
                   "http_status": None, "latency_ms": None, "bytes": None, "detail": ""}
            if cred:
                if not os.environ.get(cred):
                    row.update(status="SKIPPED", detail=f"set {cred} to test (free registration)", domain="firms.modaps.eosdis.nasa.gov")
                    results.append(row)
                    continue
                url = f"https://firms.modaps.eosdis.nasa.gov/api/area/csv/{FIRMS_KEY}/VIIRS_SNPP_NRT/79,22,81,24/1"
            row["domain"] = httpx.URL(url).host
            t0 = time.monotonic()
            try:
                r = client.request(method, url, json=body)
                row.update(http_status=r.status_code, latency_ms=round((time.monotonic() - t0) * 1000), bytes=len(r.content),
                           content_type=r.headers.get("content-type", ""))
                ok = r.status_code < 400 and validate(r)
                row.update(status="OK" if ok else "FAILED", detail="" if ok else f"unexpected response ({r.status_code}, {r.text[:80]!r})")
            except Exception as exc:  # noqa: BLE001 — report every failure mode
                row.update(status="FAILED", latency_ms=round((time.monotonic() - t0) * 1000), detail=f"{type(exc).__name__}: {str(exc)[:160]}")
            results.append(row)

    width = max(len(r["provider"] + r["purpose"]) for r in results) + 3
    print(f"Voyed Aether connectivity check — {datetime.now(UTC).isoformat(timespec='seconds')}\n")
    for r in results:
        label = f"{r['provider']} · {r['purpose']}".ljust(width)
        extra = f"{r['http_status']} {r['latency_ms']} ms {r['bytes']} B" if r["http_status"] else ""
        print(f"{r['status']:<8} {label} {r['domain'] or '':<42} {extra} {r['detail']}")
    req_failed = [r for r in results if r["required"] and r["status"] != "OK"]
    print(f"\n{sum(r['status'] == 'OK' for r in results)} OK · {len(req_failed)} required endpoint(s) failing · "
          f"{sum(r['status'] == 'SKIPPED' for r in results)} skipped (credentials)")
    if args.json:
        with open(args.json, "w") as f:
            json.dump({"checked_at": datetime.now(UTC).isoformat(), "results": results}, f, indent=2)
    return 1 if req_failed else 0


if __name__ == "__main__":
    sys.exit(main())
