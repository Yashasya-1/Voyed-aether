"""Adapter tests against labelled fixtures (see fixtures/README.md). No network."""
import asyncio
import json
from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest
from aether_ingest import HttpClient, HttpConfig, MissingCredentials, UpstreamUnavailable, ValidationFailed, build_adapters
from aether_ingest.adapters.indices import parse_kyoto_dst
from aether_ingest.model import BBox, GeoPoint, IndexStatus, Observation, ObservationKind
from aether_ingest.net import redact
from aether_ingest.units import convert, dynamic_pressure_npa

FX = Path(__file__).parent / "fixtures"
ROUTES = {
    "noaa-planetary-k-index.json": "swpc_kp_sample.json", "rtsw_wind_1m": "swpc_rtsw_wind_sample.json", "rtsw_mag_1m": "swpc_rtsw_mag_sample.json",
    "xrays-1-day": "swpc_xray_sample.json", "integral-protons": "swpc_protons_sample.json", "xray-flares": "swpc_flares_sample.json",
    "noaa-scales": "swpc_scales_sample.json", "alerts.json": "swpc_alerts_sample.json", "kp.gfz.de": "gfz_kp_2024-05-10_12.json",
    "dst_provisional/202405": "kyoto_dst_202405_excerpt.html", "api.open-meteo.com": "open_meteo_forecast_SIMULATED.json",
    "power.larc.nasa.gov": "nasa_power_SIMULATED.json", "firms.modaps": "firms_area_SIMULATED.csv", "earth-search": "stac_search_SIMULATED.json",
    "celestrak.org": "celestrak_SIMULATED.json",
}


def handler(req: httpx.Request) -> httpx.Response:
    url = str(req.url)
    if "dst_final" in url:
        return httpx.Response(404, text="not found")
    for k, f in ROUTES.items():
        if k in url:
            body = (FX / f).read_bytes()
            ctype = "application/json" if f.endswith(".json") else "text/plain"
            return httpx.Response(200, content=body, headers={"content-type": ctype})
    return httpx.Response(404)


def adapters(creds=None, h=handler):
    http = HttpClient(HttpConfig(retries=2, backoff_base_s=0.01, min_interval_s={}), transport=httpx.MockTransport(h))
    return build_adapters(http, creds or {}), http


def run(c):
    return asyncio.run(c)


# ------------------------------------------------------------- model & units
def test_units():
    assert convert(36, "km/h", "m/s") == pytest.approx(10.0)
    assert convert(97.4, "kPa", "hPa") == pytest.approx(974.0)
    assert convert(300, "K", "degC") == pytest.approx(26.85)
    assert convert(24, "kW-hr/m^2/day", "W/m2") == pytest.approx(1000.0)
    assert convert(8.64, "MJ/m^2/day", "W/m2") == pytest.approx(100.0)
    assert convert(None, "K", "degC") is None
    with pytest.raises(ValueError):
        convert(1, "furlong", "m")
    with pytest.raises(ValueError):
        convert(1, "K", "m/s")


def test_dynamic_pressure():
    # n = 5 cm^-3, v = 400 km/s → 1.6726e-6 * 5 * 160000 = 1.338 nPa (textbook quiet value ~1–2 nPa)
    assert dynamic_pressure_npa(5, 400) == pytest.approx(1.338, rel=1e-3)


def test_observation_enforces_units_and_utc():
    with pytest.raises(ValueError):
        Observation("x", "air_temperature_2m", 300.0, "K", datetime.now(UTC), ObservationKind.REANALYSIS)
    with pytest.raises(ValueError):
        Observation("x", "kp_index", 1.0, "1", datetime(2024, 1, 1), ObservationKind.DERIVED_INDEX)
    o = Observation("x", "kp_index", float("nan"), "1", datetime.now(UTC), ObservationKind.DERIVED_INDEX)
    assert o.value is None  # NaN is missing, never a number


def test_bbox_validation():
    with pytest.raises(ValueError):
        BBox(10, 10, 5, 20)
    assert BBox(77, 28, 78, 29).area_deg2 == 1


def test_redaction():
    assert "ABCDEF1234567890ABCD" not in redact("https://firms.modaps.eosdis.nasa.gov/api/area/csv/ABCDEF1234567890ABCD/VIIRS/1,2,3,4/1")
    assert redact("https://x/y?api_key=secret&a=1") == "https://x/y?api_key=***&a=1"


# ------------------------------------------------------------- SWPC
def test_swpc_kp_is_realtime_estimate():
    a, _ = adapters()
    b = run(a["noaa-swpc"].kp())
    assert len(b.observations) == 3
    assert all(o.index_status == IndexStatus.REALTIME_ESTIMATE and o.kind == ObservationKind.DERIVED_INDEX for o in b.observations)
    assert b.provenance.url.startswith("https://services.swpc.noaa.gov/")


def test_swpc_solar_wind_uses_active_spacecraft_only():
    a, _ = adapters()
    b = run(a["noaa-swpc"].solar_wind(hours=24 * 3650))
    speeds = [o.value for o in b.series("solar_wind_speed")]
    assert speeds == [382.7]  # the inactive (simulated) 999 km/s record is excluded
    assert b.series("proton_density")[0].unit == "cm-3"
    assert b.observations[0].kind == ObservationKind.DIRECT_OBSERVATION


def test_swpc_imf():
    a, _ = adapters()
    b = run(a["noaa-swpc"].imf(hours=24 * 3650))
    assert [o.value for o in b.series("imf_bz_gsm")] == [3.12]
    assert b.series("imf_bt")[0].value == 3.84


def test_swpc_xray_channels_and_contamination_flag():
    a, _ = adapters()
    b = run(a["noaa-swpc"].xray())
    assert b.series("xray_flux_long")[0].value == pytest.approx(1.88e-7, rel=1e-2)
    assert b.series("xray_flux_short")[0].quality == "electron_contamination"


def test_swpc_protons_only_ge10():
    a, _ = adapters()
    b = run(a["noaa-swpc"].protons())
    assert len(b.observations) == 1 and b.observations[0].unit == "pfu"


def test_swpc_scales_flares_alerts():
    a, _ = adapters()
    scales, prov = run(a["noaa-swpc"].scales())
    assert scales == {"as_of": "2026-12-02T07:17:00Z", "R": 0, "S": 0, "G": 0, "note": scales["note"]}
    flares, _ = run(a["noaa-swpc"].flares())
    assert flares[0]["max_class"] == "B3.1"
    alerts, _ = run(a["noaa-swpc"].alerts())
    assert alerts[0]["title"].startswith("WATCH: Geomagnetic Storm Category G1")


# ------------------------------------------------------------- indices
def test_gfz_kp_definitive_may_2024():
    a, _ = adapters()
    b = run(a["gfz-kp"].kp(datetime(2024, 5, 10, tzinfo=UTC), datetime(2024, 5, 12, 21, tzinfo=UTC)))
    assert len(b.observations) == 24
    assert max(o.value for o in b.observations) == 9.0
    assert all(o.index_status == IndexStatus.DEFINITIVE for o in b.observations)


def test_kyoto_dst_parser_real_excerpt():
    rows, status = parse_kyoto_dst((FX / "kyoto_dst_202405_excerpt.html").read_text(), 2024, 5)
    assert status == "PROVISIONAL" and len(rows) == 72
    vals = dict(rows)
    assert vals[datetime(2024, 5, 11, 2, tzinfo=UTC)] == -406       # column 3 = 02–03 UT
    assert min(v for _, v in rows) == -406
    assert vals[datetime(2024, 5, 10, 0, tzinfo=UTC)] == 12
    assert vals[datetime(2024, 5, 12, 15, tzinfo=UTC)] == -96


def test_kyoto_falls_back_from_final_to_provisional():
    a, _ = adapters()
    b = run(a["wdc-kyoto-dst"].month(2024, 5))
    assert b.observations[0].index_status == IndexStatus.PROVISIONAL
    assert "dst_provisional" in b.provenance.url


# ------------------------------------------------------------- atmosphere
def test_open_meteo_units_kinds_and_missing():
    a, _ = adapters()
    b = run(a["open-meteo"].forecast(GeoPoint(23.18, 79.99), ["air_temperature_2m", "wind_speed_10m", "cape"], model="gfs"))
    ws = b.series("wind_speed_10m")
    assert ws[0].value == pytest.approx(10.0) and ws[0].unit == "m/s"     # 36 km/h → 10 m/s
    t = b.series("air_temperature_2m")
    assert t[0].kind == ObservationKind.MODEL_OUTPUT                       # past valid time
    assert t[-1].kind == ObservationKind.FORECAST and t[-1].value is None  # future valid time, missing stays missing
    assert b.missing_variables == ["cape"]                                 # all-null variable reported absent
    assert "GFS" in b.provenance.underlying_system


def test_open_meteo_rejects_unbounded_requests():
    a, _ = adapters()
    with pytest.raises(ValueError):
        run(a["open-meteo"].forecast(GeoPoint(0, 0), ["air_temperature_2m"], forecast_days=40))
    with pytest.raises(ValueError):
        run(a["open-meteo"].archive_hourly(GeoPoint(0, 0), ["air_temperature_2m"], date(2020, 1, 1), date(2021, 1, 1)))


def test_open_meteo_archive_reports_unavailable_vars():
    a, _ = adapters()
    b = run(a["open-meteo"].archive_hourly(GeoPoint(23.18, 79.99), ["air_temperature_2m", "visibility"], date(2020, 1, 1), date(2020, 1, 2)))
    assert "visibility" in b.missing_variables and all(o.kind == ObservationKind.REANALYSIS for o in b.observations)


def test_nasa_power_units_fill_and_kinds():
    a, _ = adapters()
    b = run(a["nasa-power"].daily(GeoPoint(28.6, 77.2), ["air_temperature_2m_max", "surface_pressure", "shortwave_radiation"],
                                  date(2024, 5, 25), date(2024, 5, 27)))
    tmax = b.series("air_temperature_2m_max")
    assert [o.value for o in tmax] == [44.1, 45.0, None]                    # -999 fill → missing
    assert b.series("surface_pressure")[0].value == pytest.approx(974.0)   # kPa → hPa
    sw = b.series("shortwave_radiation")[0]
    assert sw.value == pytest.approx(300.0) and sw.kind == ObservationKind.SATELLITE_DERIVED
    assert tmax[0].kind == ObservationKind.REANALYSIS
    assert any("fill" in w for w in b.warnings)


# ------------------------------------------------------------- EO, credentials, orbital
def test_firms_requires_key_and_never_fabricates():
    a, _ = adapters()
    with pytest.raises(MissingCredentials) as e:
        run(a["nasa-firms"].area(BBox(80, 21, 82, 23)))
    assert "FIRMS_MAP_KEY" in str(e.value)


def test_firms_parses_with_key_and_redacts():
    a, http = adapters({"FIRMS_MAP_KEY": "0123456789abcdef0123456789abcdef"})
    b = run(a["nasa-firms"].area(BBox(80, 21, 82, 23)))
    assert len(b.observations) == 2 and b.observations[1].value is None   # missing FRP stays missing
    assert b.observations[0].time == datetime(2026, 12, 1, 8, 12, tzinfo=UTC)
    assert "0123456789abcdef" not in b.provenance.url and all("0123456789abcdef" not in r.url for r in http.log)


def test_stac_search_reads_scale_offset():
    a, _ = adapters()
    res = run(a["earth-search-s2"].search(BBox(79.9, 23.0, 80.1, 23.2), date(2025, 12, 1), date(2025, 12, 31)))
    red = res["items"][0]["assets"]["red"]
    assert red["scale"] == 0.0001 and red["offset"] == -0.1


def test_celestrak_validation():
    a, _ = adapters()
    recs, prov, _ = run(a["celestrak-gp"].by_norad(25544))
    assert recs[0]["NORAD_CAT_ID"] == 25544 and prov["source_id"] == "celestrak-gp"
    with pytest.raises(ValueError):
        run(a["celestrak-gp"].search_name("x; drop table"))


# ------------------------------------------------------------- resilience
def test_upstream_failure_raises_and_logs():
    a, http = adapters(h=lambda r: httpx.Response(503))
    with pytest.raises(UpstreamUnavailable):
        run(a["noaa-swpc"].kp())
    assert http.log[-1].status == "failed" and http.log[-1].http_status == 503


def test_stale_cache_served_with_warning():
    calls = {"n": 0}

    def flaky(req):
        calls["n"] += 1
        return handler(req) if calls["n"] == 1 else httpx.Response(500)
    a, http = adapters(h=flaky)
    run(a["noaa-swpc"].kp())
    for k, e in list(http._cache.items()):
        http._cache[k] = (e[0] - 10**6, *e[1:])
    b = run(a["noaa-swpc"].kp())
    assert b.observations and any("serving last successful retrieval" in w for w in b.warnings)


def test_rate_limit_429_reported():
    a, http = adapters(h=lambda r: httpx.Response(429, headers={"retry-after": "120"}))
    with pytest.raises(UpstreamUnavailable):
        run(a["noaa-swpc"].kp())
    assert http.log[-1].status == "rate_limited"


def test_invalid_payload_rejected():
    a, _ = adapters(h=lambda r: httpx.Response(200, json={"not": "a list"}))
    with pytest.raises(ValidationFailed):
        run(a["noaa-swpc"].kp())


def test_cache_bounded():
    http = HttpClient(HttpConfig(cache_max_entries=2))
    for i in range(5):
        http._cache_put(str(i), 60, b"x", 10, datetime.now(UTC))
    assert http.cache_stats()["entries"] == 2


_ = json
