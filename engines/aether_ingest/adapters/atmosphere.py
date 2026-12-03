"""Atmospheric adapters: Open-Meteo (NWP forecasts, ERA5 reanalysis) and NASA POWER (daily MERRA-2 / CERES).

Open-Meteo variable names verified against https://open-meteo.com/en/docs (2026-12-02).
NASA POWER structure: {"properties": {"parameter": {NAME: {"YYYYMMDD": value}}}, "parameters": {NAME: {"units": …}},
"header": {"fill_value": -999, "sources": [...]}} (documented examples; fill value -999).
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

from ..model import DataBundle, GeoPoint, Observation, ObservationKind
from ..net import ValidationFailed
from ..units import convert
from .base import Adapter, SourceInfo, parse_time

# canonical -> open-meteo hourly variable
OM_HOURLY = {
    "air_temperature_2m": "temperature_2m", "surface_temperature": "soil_temperature_0cm", "pressure_msl": "pressure_msl",
    "surface_pressure": "surface_pressure", "relative_humidity_2m": "relative_humidity_2m", "dew_point_2m": "dew_point_2m",
    "precipitation": "precipitation", "wind_speed_10m": "wind_speed_10m", "wind_direction_10m": "wind_direction_10m",
    "wind_gusts_10m": "wind_gusts_10m", "cloud_cover": "cloud_cover", "visibility": "visibility",
    "shortwave_radiation": "shortwave_radiation", "cape": "cape", "soil_moisture_surface": "soil_moisture_0_to_1cm",
}
# ERA5 archive naming differs; skin temperature, visibility and CAPE are reported missing rather than substituted.
OM_HOURLY_ARCHIVE = {**{k: v for k, v in OM_HOURLY.items() if k not in ("visibility", "cape", "surface_temperature")},
                     "soil_moisture_surface": "soil_moisture_0_to_7cm"}

OM_MODELS = {
    "best_match": ("https://api.open-meteo.com/v1/forecast", "Open-Meteo best-match blend of national NWP models (incl. ECMWF IFS, NOAA GFS, DWD ICON)"),
    "gfs": ("https://api.open-meteo.com/v1/gfs", "NOAA NCEP GFS global model (0.11°–0.25°, 4 runs/day) served by Open-Meteo"),
    "ecmwf": ("https://api.open-meteo.com/v1/ecmwf", "ECMWF IFS open-data global model (0.25°) served by Open-Meteo"),
}
OM_ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
CANON_UNITS = {"air_temperature_2m": "degC", "surface_temperature": "degC", "pressure_msl": "hPa", "surface_pressure": "hPa",
               "relative_humidity_2m": "%", "dew_point_2m": "degC", "precipitation": "mm", "wind_speed_10m": "m/s",
               "wind_direction_10m": "deg", "wind_gusts_10m": "m/s", "cloud_cover": "%", "visibility": "m",
               "shortwave_radiation": "W/m2", "cape": "J/kg", "soil_moisture_surface": "m3/m3"}


class OpenMeteoAdapter(Adapter):
    info = SourceInfo(
        source_id="open-meteo", name="Open-Meteo weather API", provider="Open-Meteo.com",
        dataset="NWP forecasts (GFS, ECMWF IFS, best-match) and ERA5 historical reanalysis",
        underlying_system="Numerical weather prediction models (not observations); historical API uses ECMWF ERA5/ERA5-Land reanalysis",
        licence="Data CC BY 4.0; free API for non-commercial use only", attribution="Weather data by Open-Meteo.com (CC BY 4.0)",
        commercial_use="NOT permitted on the free API — requires an Open-Meteo paid plan",
        domains=("api.open-meteo.com", "archive-api.open-meteo.com", "geocoding-api.open-meteo.com"), docs_url="https://open-meteo.com/en/docs",
        update_frequency="model dependent (GFS 6-hourly)", latency="hours (forecast); ~5 days (ERA5)", resolution="model grid 0.1°–0.25°",
        formats=("json",), variables=tuple(OM_HOURLY), probe_url="https://api.open-meteo.com/v1/forecast?latitude=23.18&longitude=79.99&current=temperature_2m",
        notes="Free tier: <10,000 calls/day, 5,000/hour, 600/minute.",
    )

    def _parse_hourly(self, payload: dict, variables: list[str], kind_for_time, underlying: str, url: str, retrieved, cached,
                      names: dict[str, str] = OM_HOURLY) -> DataBundle:
        if "hourly" not in payload or "time" not in payload["hourly"]:
            raise ValidationFailed(payload.get("reason") or "Open-Meteo response has no hourly block")
        units = payload.get("hourly_units", {})
        point = GeoPoint(float(payload["latitude"]), float(payload["longitude"]), payload.get("elevation"))
        times = [parse_time(t) for t in payload["hourly"]["time"]]
        obs, missing = [], []
        for var in variables:
            key = names[var]
            vals = payload["hourly"].get(key)
            if vals is None or all(v is None for v in vals):
                missing.append(var)
                continue
            for t, v in zip(times, vals, strict=False):
                value = convert(v, units.get(key, CANON_UNITS[var]), CANON_UNITS[var]) if v is not None else None
                obs.append(Observation(self.info.source_id, var, value, CANON_UNITS[var], t, kind_for_time(t), location=point, platform=underlying,
                                       extra={"source_variable": key}))
        b = DataBundle(obs, self.provenance(url, retrieved, cached, underlying=underlying), requested_variables=variables, missing_variables=missing)
        b.warnings.append(f"Values are for the model grid cell nearest {point.latitude:.3f}, {point.longitude:.3f} "
                          f"(grid elevation {point.elevation_m} m), not a station measurement.")
        return b

    async def forecast(self, point: GeoPoint, variables: list[str], past_days: int = 1, forecast_days: int = 3, model: str = "best_match") -> DataBundle:
        if model not in OM_MODELS:
            raise ValueError(f"model must be one of {list(OM_MODELS)}")
        if not (0 <= past_days <= 7 and 1 <= forecast_days <= 16):
            raise ValueError("past_days 0–7, forecast_days 1–16")
        unknown = [v for v in variables if v not in OM_HOURLY]
        if unknown:
            raise ValueError(f"unsupported variables: {unknown}")
        url, underlying = OM_MODELS[model]
        params = {"latitude": point.latitude, "longitude": point.longitude, "hourly": ",".join(OM_HOURLY[v] for v in variables),
                  "past_days": past_days, "forecast_days": forecast_days, "timezone": "GMT", "wind_speed_unit": "ms"}
        payload, retrieved, cached, stale = await self.http.request(self.info.source_id, url, params=params, ttl_s=1800)
        # Valid times before retrieval are model fields for the past (not measurements); after are forecasts.
        b = self._parse_hourly(payload, variables, lambda t: ObservationKind.MODEL_OUTPUT if t <= retrieved else ObservationKind.FORECAST,
                               underlying, url + "?" + "&".join(f"{k}={v}" for k, v in params.items()), retrieved, cached)
        b.warnings.append("Model run (issue) time is not reported by this endpoint; forecast lead times are therefore not available.")
        if stale:
            b.warnings.append(f"Upstream refresh failed ({stale}); serving cached values from {retrieved.isoformat()}.")
        b.stale_after_hours = None
        return b

    FIELD_KEYS = frozenset({"temperature_2m", "relative_humidity_2m", "dew_point_2m", "precipitation", "pressure_msl", "wind_speed_10m",
                            "wind_direction_10m", "wind_gusts_10m", "cape", "convective_inhibition", "lifted_index", "wind_speed_500hPa",
                            "wind_direction_500hPa", "soil_moisture_0_to_7cm", "shortwave_radiation"})

    async def fields(self, point: GeoPoint, keys: list[str], past_days: int = 0, forecast_days: int = 3, model: str = "gfs",
                     wind_unit: str = "ms") -> dict:
        """Raw hourly arrays for an allow-listed set of Open-Meteo variable names (Phase 4 indicators / FWI inputs).
        Keys the model does not provide come back as all-null and are reported missing, never filled."""
        bad = [k for k in keys if k not in self.FIELD_KEYS]
        if bad:
            raise ValueError(f"unsupported fields {bad}")
        if model not in OM_MODELS or not (0 <= past_days <= 92 and 1 <= forecast_days <= 16):
            raise ValueError("invalid model or day range")
        url, underlying = OM_MODELS[model]
        params = {"latitude": point.latitude, "longitude": point.longitude, "hourly": ",".join(keys), "past_days": past_days,
                  "forecast_days": forecast_days, "timezone": "GMT", "wind_speed_unit": wind_unit}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, url, params=params, ttl_s=1800)
        h = payload.get("hourly") if isinstance(payload, dict) else None
        if not h or "time" not in h:
            raise ValidationFailed(payload.get("reason") if isinstance(payload, dict) else "no hourly block")
        missing = [k for k in keys if not h.get(k) or all(v is None for v in h[k])]
        return {"time": [parse_time(t) for t in h["time"]], "values": {k: h.get(k) for k in keys if k not in missing}, "missing": missing,
                "units": payload.get("hourly_units", {}), "grid": [payload.get("latitude"), payload.get("longitude"), payload.get("elevation")],
                "underlying": underlying, "retrieved_at": retrieved,
                "provenance": self.provenance(url, retrieved, cached, underlying=underlying).to_dict()}

    async def archive_hourly(self, point: GeoPoint, variables: list[str], start: date, end: date) -> DataBundle:
        if end < start or (end - start).days > 92:
            raise ValueError("hourly archive requests are limited to 93 days")
        unknown = [v for v in variables if v not in OM_HOURLY]
        if unknown:
            raise ValueError(f"unsupported variables: {unknown}")
        req = [v for v in variables if v in OM_HOURLY_ARCHIVE]
        if not req:
            raise ValueError("none of the requested variables are available from the ERA5 archive")
        params = {"latitude": point.latitude, "longitude": point.longitude, "start_date": start.isoformat(), "end_date": end.isoformat(),
                  "hourly": ",".join(OM_HOURLY_ARCHIVE[v] for v in req), "timezone": "GMT", "wind_speed_unit": "ms"}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, OM_ARCHIVE, params=params, ttl_s=86400)
        b = self._parse_hourly(payload, req, lambda t: ObservationKind.REANALYSIS, "ECMWF ERA5 / ERA5-Land reanalysis via Open-Meteo",
                               OM_ARCHIVE, retrieved, cached, names=OM_HOURLY_ARCHIVE)
        b.missing_variables += [v for v in variables if v not in OM_HOURLY_ARCHIVE]
        b.requested_variables = variables
        return b

    async def forecast_multi(self, points: list[GeoPoint], variables: list[str], past_days: int = 1, forecast_days: int = 3,
                             model: str = "best_match") -> list[DataBundle]:
        """Hourly model output/forecast for up to 25 sampling points in ONE upstream request (Open-Meteo accepts
        comma-separated coordinates and returns one result per location, in order)."""
        if not 1 <= len(points) <= 25:
            raise ValueError("1–25 points per request")
        if len(points) == 1:
            return [await self.forecast(points[0], variables, past_days, forecast_days, model)]
        if model not in OM_MODELS:
            raise ValueError(f"model must be one of {list(OM_MODELS)}")
        if not (0 <= past_days <= 92 and 1 <= forecast_days <= 16):
            raise ValueError("past_days 0–92, forecast_days 1–16")
        unknown = [v for v in variables if v not in OM_HOURLY]
        if unknown:
            raise ValueError(f"unsupported variables: {unknown}")
        url, underlying = OM_MODELS[model]
        params = {"latitude": ",".join(f"{p.latitude:.5f}" for p in points), "longitude": ",".join(f"{p.longitude:.5f}" for p in points),
                  "hourly": ",".join(OM_HOURLY[v] for v in variables), "past_days": past_days, "forecast_days": forecast_days,
                  "timezone": "GMT", "wind_speed_unit": "ms"}
        payload, retrieved, cached, stale = await self.http.request(self.info.source_id, url, params=params, ttl_s=1800)
        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(points):
            raise ValidationFailed(f"Open-Meteo returned {len(items)} locations for {len(points)} requested")
        full = url + "?" + "&".join(f"{k}={v}" for k, v in params.items())
        out = []
        for it in items:
            b = self._parse_hourly(it, variables, lambda t: ObservationKind.MODEL_OUTPUT if t <= retrieved else ObservationKind.FORECAST,
                                   underlying, full, retrieved, cached)
            b.warnings.append("Model run (issue) time is not reported by this endpoint; forecast lead times are measured from retrieval time.")
            if stale:
                b.warnings.append(f"Upstream refresh failed ({stale}); serving cached values from {retrieved.isoformat()}.")
            b.stale_after_hours = None
            out.append(b)
        return out

    async def elevation(self, points: list[GeoPoint]) -> dict:
        """Terrain elevation (m) for up to 100 points from Open-Meteo's elevation API (Copernicus DEM GLO-90, ~90 m)."""
        if not 1 <= len(points) <= 100:
            raise ValueError("1–100 points per elevation request")
        params = {"latitude": ",".join(f"{p.latitude:.5f}" for p in points), "longitude": ",".join(f"{p.longitude:.5f}" for p in points)}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, "https://api.open-meteo.com/v1/elevation", params=params, ttl_s=30 * 86400)
        elev = payload.get("elevation") if isinstance(payload, dict) else None
        if not isinstance(elev, list) or len(elev) != len(points):
            raise ValidationFailed("unexpected elevation payload")
        vals = [float(e) if isinstance(e, (int, float)) and -500 < e < 9000 else None for e in elev]
        return {"elevation_m": vals, "dataset": "Copernicus DEM GLO-90 (via Open-Meteo elevation API)", "resolution": "~90 m",
                "provenance": self.provenance("https://api.open-meteo.com/v1/elevation", retrieved, cached, dataset="Copernicus DEM GLO-90").to_dict(),
                "attribution": "© DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA"}

    async def grid(self, latitudes: list[float], longitudes: list[float], variable: str, model: str = "best_match") -> dict:
        """Current model value at up to 100 points in one request (globe layer sampling)."""
        if len(latitudes) != len(longitudes) or not 1 <= len(latitudes) <= 100:
            raise ValueError("1–100 points required")
        url, underlying = OM_MODELS[model]
        key = OM_HOURLY[variable]
        params = {"latitude": ",".join(f"{x:.3f}" for x in latitudes), "longitude": ",".join(f"{x:.3f}" for x in longitudes),
                  "current": key, "timezone": "GMT", "wind_speed_unit": "ms"}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, url, params=params, ttl_s=1800)
        items = payload if isinstance(payload, list) else [payload]
        points = []
        for it in items:
            cur, units = it.get("current") or {}, it.get("current_units") or {}
            v = cur.get(key)
            points.append({"latitude": it.get("latitude"), "longitude": it.get("longitude"),
                           "value": None if v is None else convert(v, units.get(key, CANON_UNITS[variable]), CANON_UNITS[variable]),
                           "time": parse_time(cur["time"]).isoformat() if cur.get("time") else None})
        return {"variable": variable, "unit": CANON_UNITS[variable], "kind": str(ObservationKind.MODEL_OUTPUT), "underlying_system": underlying,
                "points": points, "provenance": self.provenance(url, retrieved, cached, underlying=underlying).to_dict()}


# ------------------------------------------------------------------------- NASA POWER
POWER_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
POWER_PARAMS = {  # canonical -> (POWER parameter, observation kind, underlying)
    "air_temperature_2m": ("T2M", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "air_temperature_2m_max": ("T2M_MAX", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "air_temperature_2m_min": ("T2M_MIN", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "dew_point_2m": ("T2MDEW", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "surface_temperature": ("TS", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "relative_humidity_2m": ("RH2M", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "precipitation": ("PRECTOTCORR", ObservationKind.REANALYSIS, "MERRA-2 bias-corrected precipitation"),
    "surface_pressure": ("PS", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "wind_speed_10m": ("WS10M", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "wind_speed_10m_max": ("WS10M_MAX", ObservationKind.REANALYSIS, "MERRA-2 / GEOS-FP-IT"),
    "shortwave_radiation": ("ALLSKY_SFC_SW_DWN", ObservationKind.SATELLITE_DERIVED, "CERES SYN1deg / FLASHFlux"),
    "soil_wetness_surface": ("GWETTOP", ObservationKind.REANALYSIS, "MERRA-2 land model"),
}
POWER_TO_CANON_UNIT = {"air_temperature_2m": "degC", "air_temperature_2m_max": "degC", "air_temperature_2m_min": "degC", "dew_point_2m": "degC",
                       "surface_temperature": "degC", "relative_humidity_2m": "%", "precipitation": "mm", "surface_pressure": "hPa",
                       "wind_speed_10m": "m/s", "wind_speed_10m_max": "m/s", "shortwave_radiation": "W/m2", "soil_wetness_surface": "1"}


class NasaPowerAdapter(Adapter):
    info = SourceInfo(
        source_id="nasa-power", name="NASA POWER daily point data", provider="NASA Langley Research Center (POWER project)",
        dataset="POWER Daily API (community RE)",
        underlying_system="Meteorology: NASA GMAO MERRA-2 reanalysis (GEOS FP-IT for recent days). Solar: CERES SYN1deg / FLASHFlux satellite products. 0.5°×0.625° grid.",
        licence="NASA open data — no restrictions; acknowledgement requested", attribution="Data: NASA Langley Research Center POWER Project",
        commercial_use="Permitted", domains=("power.larc.nasa.gov",), docs_url="https://power.larc.nasa.gov/docs/services/api/temporal/daily/",
        update_frequency="daily", latency="met: several days (FP-IT); solar: ~7 days (FLASHFlux)", resolution="0.5° × 0.625°",
        formats=("json", "csv"), variables=tuple(POWER_PARAMS),
        probe_url=f"{POWER_URL}?parameters=T2M&community=RE&longitude=79.99&latitude=23.18&start=20240101&end=20240102&format=JSON",
        notes="Daily values from 1981 — suitable for climatology baselines (≥30 years).",
    )

    async def daily(self, point: GeoPoint, variables: list[str], start: date, end: date) -> DataBundle:
        unknown = [v for v in variables if v not in POWER_PARAMS]
        if unknown:
            raise ValueError(f"unsupported variables for NASA POWER: {unknown}")
        if end < start or (end - start).days > 366 * 45:
            raise ValueError("invalid period (max 45 years)")
        if len(variables) > 20:
            raise ValueError("NASA POWER accepts at most 20 parameters per request")
        names = [POWER_PARAMS[v][0] for v in variables]
        params = {"parameters": ",".join(names), "community": "RE", "longitude": point.longitude, "latitude": point.latitude,
                  "start": start.strftime("%Y%m%d"), "end": end.strftime("%Y%m%d"), "format": "JSON", "time-standard": "UTC"}
        payload, retrieved, cached, _ = await self.http.request(self.info.source_id, POWER_URL, params=params, ttl_s=24 * 3600)
        try:
            data = payload["properties"]["parameter"]
        except (KeyError, TypeError):
            raise ValidationFailed(f"unexpected POWER payload: {str(payload)[:200]}") from None
        fill = float((payload.get("header") or {}).get("fill_value", -999))
        units = {k: (v or {}).get("units", "") for k, v in (payload.get("parameters") or {}).items()}
        obs, missing, rejected = [], [], 0
        for var in variables:
            name, kind, underlying = POWER_PARAMS[var]
            series = data.get(name)
            if not series:
                missing.append(var)
                continue
            src_unit = units.get(name) or POWER_TO_CANON_UNIT[var]
            if var == "precipitation":
                src_unit = "mm"
            if var == "soil_wetness_surface":
                src_unit = "1"
            for day, v in series.items():
                try:
                    t = datetime.strptime(day, "%Y%m%d").replace(tzinfo=UTC)
                except ValueError:
                    rejected += 1
                    continue
                val = None if v is None or float(v) == fill else convert(float(v), src_unit, POWER_TO_CANON_UNIT[var])
                obs.append(Observation(self.info.source_id, var, val, POWER_TO_CANON_UNIT[var], t, kind, location=point, platform=underlying,
                                       extra={"aggregation": "daily (UTC day)"}))
        url = POWER_URL + "?" + "&".join(f"{k}={v}" for k, v in params.items())
        b = DataBundle(obs, self.provenance(url, retrieved, cached), requested_variables=variables, missing_variables=missing, rejected_records=rejected)
        b.warnings.append("Grid-cell values (0.5°×0.625°) from reanalysis/satellite products — not station observations.")
        n_missing = sum(1 for o in obs if o.value is None)
        if n_missing:
            b.warnings.append(f"{n_missing} daily value(s) were fill values ({fill:g}) and are reported as missing.")
        return b


def daterange_days(start: date, end: date) -> int:
    return (end - start).days + 1


_ = timedelta
