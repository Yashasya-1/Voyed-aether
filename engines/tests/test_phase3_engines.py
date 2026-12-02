"""Phase 3 engine tests. Each test states its evidence type:
  [analytic]  closed-form or published reference value
  [synthetic] constructed input with a known answer (SYNTHETIC — not an observation)
  [behaviour] rule/validation behaviour
"""
import io
import json
import math
import sqlite3
import struct
import zipfile
from datetime import UTC, datetime, timedelta

import numpy as np
import pytest
from aether_engines.exposure import orbital as O
from aether_engines.exposure import terrestrial as E
from aether_engines.geospatial import geo001 as G
from aether_engines.geospatial import geo_io
from aether_engines.infrastructure import classification as C
from aether_engines.infrastructure import explanation as X
from aether_engines.infrastructure import vulnerability as V
from aether_engines.orbital_mechanics import drag as D
from aether_engines.thresholds import thr001 as T
from shapely.geometry import LineString, Point, Polygon, box

T0 = datetime(2026, 6, 1, 0, tzinfo=UTC)


# =============================================================================== GEO-001
def dms(d, m, s, neg=False):
    v = d + m / 60 + s / 3600
    return -v if neg else v


def test_geodesic_distance_vincenty_reference():  # [analytic] Vincenty (1975) Flinders Peak → Buninyong, 54 972.271 m
    d = G.distance_m(dms(144, 25, 29.52440), dms(37, 57, 3.72030, True), dms(143, 55, 35.38390), dms(37, 39, 10.15610, True))
    assert d == pytest.approx(54972.271, abs=0.01)


def test_equatorial_degree_length():  # [analytic] 1° of longitude on the WGS-84 equator = a·π/180 = 111 319.4908 m
    assert G.distance_m(0, 0, 1, 0) == pytest.approx(6378137.0 * math.pi / 180, abs=1e-3)


def _band_area(lat1, lat2, dlon_deg):  # [analytic] ellipsoidal quadrangle area (authalic formula)
    a, f = 6378137.0, 1 / 298.257223563
    e2 = f * (2 - f)
    e = math.sqrt(e2)
    b2 = a * a * (1 - e2)

    def q(phi):
        s = math.sin(phi)
        return s / (1 - e2 * s * s) + math.log((1 + e * s) / (1 - e * s)) / (2 * e)
    return math.radians(dlon_deg) * b2 / 2 * (q(math.radians(lat2)) - q(math.radians(lat1)))


@pytest.mark.parametrize("lat", [0.0, 23.0, 60.0])
def test_geodesic_area_matches_ellipsoidal_quadrangle(lat):
    # pyproj integrates geodesic edges; parallels are not geodesics, so densify the polygon to compare (≤ 0.01 %).
    poly = Polygon([(78 + i / 100, lat) for i in range(101)] + [(79 - i / 100, lat + 1) for i in range(101)])
    assert G.area_m2(poly) == pytest.approx(_band_area(lat, lat + 1, 1), rel=1e-4)


def test_validation_rejects_bad_input():  # [behaviour]
    with pytest.raises(G.GeometryError, match="swap"):
        G.validate_lonlat(80, 95)
    with pytest.raises(G.GeometryError, match="antimeridian"):
        G.parse_geometry({"type": "LineString", "coordinates": [[179, 0], [-179, 0]]})
    with pytest.raises(G.GeometryError, match="invalid geometry"):
        G.parse_geometry({"type": "Polygon", "coordinates": [[[0, 0], [1, 1], [1, 0], [0, 1], [0, 0]]]})  # bow-tie
    with pytest.raises(G.GeometryError, match="vertices"):
        G.parse_geometry({"type": "LineString", "coordinates": [[0, i * 1e-5] for i in range(30)]}, max_vertices=10)
    with pytest.raises(G.GeometryError, match="unsupported"):
        G.parse_geometry({"type": "GeometryCollection", "geometries": []})


def test_buffer_area_close_to_circle():  # [analytic] 64-gon inscribed area ratio (n/2π)·sin(2π/n) ≈ 0.99839
    b = G.buffer(Point(77.2, 28.6), 1000.0, resolution=16)
    assert G.area_m2(b) / (math.pi * 1e6) == pytest.approx(64 / (2 * math.pi) * math.sin(2 * math.pi / 64), rel=2e-3)


def test_point_to_geometry_distance_and_inside():  # [analytic]
    sq = box(78.0, 23.0, 78.1, 23.1)
    assert G.distance_to_geometry_m(78.05, 23.05, sq) == 0.0
    # due north of the box top edge by 0.01°: meridian arc ≈ 1 107 m at 23° (geodesic reference)
    ref = G.distance_m(78.05, 23.1, 78.05, 23.11)
    assert G.distance_to_geometry_m(78.05, 23.11, sq) == pytest.approx(ref, rel=1e-3)


def test_overlap_fraction_half():  # [synthetic]
    a, h = box(78, 23, 78.02, 23.02), box(78.01, 22.9, 78.1, 23.1)
    ov = G.overlap(a, h)
    assert ov["intersects"] and ov["overlap_fraction"] == pytest.approx(0.5, rel=2e-3)
    ln = LineString([(78.0, 23.01), (78.02, 23.01)])
    assert G.overlap(ln, h)["overlap_fraction"] == pytest.approx(0.5, rel=2e-3)


def test_sample_points_line_and_polygon():  # [synthetic]
    ln = LineString([(75.0, 26.0), (75.5, 26.0)])
    pts = G.sample_points(ln, spacing_m=10_000, max_points=25)
    assert pts[0] == pytest.approx((75.0, 26.0), abs=1e-6) and pts[-1] == pytest.approx((75.5, 26.0), abs=1e-6)
    assert 5 <= len(pts) <= 25
    poly = box(72.0, 26.0, 72.3, 26.3)
    pp = G.sample_points(poly, spacing_m=5_000, max_points=20)
    assert len(pp) <= 20 and all(poly.covers(Point(p)) for p in pp)


def test_spatial_index_within():  # [synthetic]
    items = [G.IndexedItem(str(i), Point(77 + i * 0.1, 28), {}) for i in range(10)]
    idx = G.SpatialIndex(items)
    hits = idx.within(77.0, 28.0, 25_000)
    assert [h[0].id for h in hits] == ["0", "1", "2"]
    assert hits[1][1] == pytest.approx(G.distance_m(77, 28, 77.1, 28), rel=1e-3)


def _utm_raster(tmp_path, fn, values, epsg=32644, x0=500000, y0=2600000, res=100):
    import rasterio
    from rasterio.transform import from_origin
    p = tmp_path / fn
    with rasterio.open(p, "w", driver="GTiff", width=values.shape[1], height=values.shape[0], count=1, dtype="float32",
                       crs=f"EPSG:{epsg}", transform=from_origin(x0, y0, res, res), nodata=-9999) as ds:
        ds.write(values.astype("float32"), 1)
    return str(p)


def test_raster_sampling_and_zonal_stats_crs_aware(tmp_path):  # [synthetic] value = row index, UTM 44N raster
    vals = np.repeat(np.arange(50, dtype=float)[:, None], 50, axis=1)
    path = _utm_raster(tmp_path, "rows.tif", vals)
    lon, lat = G.transform_coords([502050], [2600000 - 2050], "EPSG:32644", "EPSG:4326")   # centre of row 20
    assert G.raster_sample(path, [(float(lon[0]), float(lat[0]))]) == [20.0]
    # polygon covering rows 10..19 fully (UTM box → WGS-84)
    poly_utm = box(501000, 2600000 - 2000, 503000, 2600000 - 1000)
    poly = G.transform_geometry(poly_utm, "EPSG:32644", "EPSG:4326")
    zs = G.zonal_stats(path, poly)
    assert zs["min"] == 10 and zs["max"] == 19 and zs["mean"] == pytest.approx(14.5, abs=0.05)
    vec = G.raster_to_vector(path, poly, 16.5)
    assert vec["type"] == "MultiPolygon" and vec["coordinates"]


def test_slope_horn_plane():  # [analytic] plane z = x·tan 30° → slope 30°
    x = np.arange(20) * 30.0
    z = np.tile(x * math.tan(math.radians(30)), (20, 1))
    s = G.slope_horn(z, 30.0, 30.0)
    assert np.nanmax(np.abs(s[1:-1, 1:-1] - 30)) < 1e-9 and np.isnan(s[0, 0])


def test_geographic_cell_size():  # [analytic] 1″ at the equator = a·π/648000 ≈ 30.92 m (prime vertical)
    dx, _ = G.geographic_cell_size_m(1 / 3600, 1 / 3600, 0.0)
    assert dx == pytest.approx(6378137 * math.pi / 648000, rel=1e-9)


# =============================================================================== geo file import
def test_csv_import_rows_and_errors():  # [behaviour]
    data = (b"name,category,latitude,longitude,asset_code,wkt\n"
            b"Plant A,solar_farm,27.0,71.9,PA-1,\n"
            b",solar_farm,27,72,,\n"
            b"Bad,solar_farm,95,72,,\n"
            b'WKT road,highway,,,,"LINESTRING (75 26, 75.5 26)"\n')
    recs, errs = geo_io.read_csv(data)
    names = [r["name"] for r in recs]
    assert "Plant A" in names and recs[0]["properties"]["asset_code"] == "PA-1"
    assert any("missing name" in e["error"] for e in errs) and any("swap" in e["error"] or "latitude" in e["error"] for e in errs)
    wkt = next(r for r in recs if r["name"] == "WKT road")
    assert wkt["geometry"]["type"] == "LineString"


def test_geojson_import_and_crs_rejection():  # [behaviour]
    fc = {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"name": "Farm", "category": "solar_farm"},
         "geometry": {"type": "Polygon", "coordinates": [[[71.9, 27.0], [72.0, 27.0], [72.0, 27.1], [71.9, 27.0]]]}},
        {"type": "Feature", "properties": {"name": "Bad"}, "geometry": {"type": "Point", "coordinates": [200, 0]}}]}
    recs, errs = geo_io.read_geojson(json.dumps(fc).encode())
    assert len(recs) == 1 and len(errs) == 1
    fc["crs"] = {"type": "name", "properties": {"name": "EPSG:3857"}}
    with pytest.raises(geo_io.ImportFileError, match="WGS-84"):
        geo_io.read_geojson(json.dumps(fc).encode())


KML = b"""<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2"><Document>
<Placemark><name>Bridge deck</name><LineString><coordinates>80.0,23.1,0 80.01,23.11,0</coordinates></LineString></Placemark>
<Placemark><name>Yard</name><ExtendedData><Data name="category"><value>industrial_building</value></Data></ExtendedData>
<Polygon><outerBoundaryIs><LinearRing><coordinates>80,23 80.01,23 80.01,23.01 80,23</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>
</Document></kml>"""


def test_kml_and_kmz_import():  # [behaviour]
    recs, errs = geo_io.read_kml(KML)
    assert [r["name"] for r in recs] == ["Bridge deck", "Yard"] and not errs
    assert recs[1]["category"] == "industrial_building" and recs[1]["geometry"]["type"] == "Polygon"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("doc.kml", KML)
    assert len(geo_io.read_kmz(buf.getvalue())[0]) == 2


def test_kml_rejects_entity_expansion():  # [behaviour] XXE / billion-laughs blocked by defusedxml
    evil = b'<?xml version="1.0"?><!DOCTYPE k [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;&a;">]><kml><Document><name>&b;</name></Document></kml>'
    with pytest.raises(geo_io.ImportFileError):
        geo_io.read_kml(evil)


def _gpkg(tmp_path, srs=4326, pts=((80.0, 23.0),), table="assets"):
    from shapely import wkb
    path = tmp_path / "t.gpkg"
    con = sqlite3.connect(path)
    con.executescript("""
      create table gpkg_spatial_ref_sys (srs_name text, srs_id integer primary key, organization text, organization_coordsys_id integer, definition text);
      create table gpkg_contents (table_name text primary key, data_type text, identifier text);
      create table gpkg_geometry_columns (table_name text, column_name text, geometry_type_name text, srs_id integer, z int, m int);""")
    con.execute("insert into gpkg_spatial_ref_sys values ('x', ?, 'EPSG', ?, '')", (srs, srs))
    con.execute("insert into gpkg_contents values (?, 'features', ?)", (table, table))
    con.execute("insert into gpkg_geometry_columns values (?, 'geom', 'POINT', ?, 0, 0)", (table, srs))
    q = '"' + table.replace('"', '""') + '"'
    con.execute(f"create table {q} (fid integer primary key, geom blob, name text, category text)")  # noqa: S608 — test builds a hostile identifier on purpose
    for i, (x, y) in enumerate(pts):
        blob = b"GP" + bytes([0, 0b0000_0001]) + struct.pack("<i", srs) + wkb.dumps(Point(x, y), byte_order=1)
        con.execute(f"insert into {q} (geom, name, category) values (?, ?, 'telecom_tower')", (blob, f"Tower {i}"))  # noqa: S608 — escaped test identifier
    con.commit()
    con.close()
    return path.read_bytes()


def test_gpkg_import_with_reprojection(tmp_path):  # [synthetic] Web Mercator → WGS-84
    x, y = G.transform_coords([80.0], [23.0], "EPSG:4326", "EPSG:3857")
    recs, errs = geo_io.read_gpkg(_gpkg(tmp_path, 3857, [(float(x[0]), float(y[0]))]))
    assert not errs and recs[0]["geometry"]["coordinates"] == pytest.approx((80.0, 23.0), abs=1e-7)


def test_gpkg_hostile_table_name_is_escaped(tmp_path):  # [behaviour] SQL identifier from an untrusted file
    recs, _ = geo_io.read_gpkg(_gpkg(tmp_path, 4326, [(80, 23)], table='a"; drop table x; --'))
    assert recs[0]["name"] == "Tower 0"


def test_import_limits():  # [behaviour]
    with pytest.raises(geo_io.ImportFileError, match="limit"):
        geo_io.read_csv(b"name\n" + b"x\n" * (3 * 1024 * 1024))
    with pytest.raises(geo_io.ImportFileError, match="unsupported"):
        geo_io.read_any("a.shp", b"x")


# =============================================================================== classification
def test_catalogue_covers_all_brief_categories():  # [behaviour]
    cat = C.catalogue()
    assert {c["group_code"] for c in cat} == {"A", "B", "C", "D", "E"}
    assert len(cat) == 39 and all(c["schema"] for c in cat)   # 12 + 8 + 5 + 5 + 9 types in the brief
    assert C.get_type("satellite").code == "leo_satellite"   # Phase 1 legacy code mapping
    funcs = {c["code"] for c in cat if c["functional"]}
    assert {"solar_farm", "airport", "bridge", "leo_satellite", "wind_farm"} <= funcs


def test_parameter_validation_never_invents_values():  # [behaviour]
    r = C.validate_parameter("solar_farm", "capacity_mw_dc", None, None, "unknown")
    assert r["value_num"] is None and r["provenance"] == "unknown"
    with pytest.raises(C.ParameterError, match="cannot have a value"):
        C.validate_parameter("solar_farm", "capacity_mw_dc", 50, "MW", "unknown")
    with pytest.raises(C.ParameterError, match="cite"):
        C.validate_parameter("solar_farm", "capacity_mw_dc", 50, "MW", "manufacturer_specification")
    with pytest.raises(C.ParameterError, match="must be given in"):
        C.validate_parameter("solar_farm", "capacity_mw_dc", 50, "kW", "user_provided")
    with pytest.raises(C.ParameterError, match="between"):
        C.validate_parameter("wind_farm", "cut_out_speed_ms", 80, "m/s", "user_provided")
    with pytest.raises(C.ParameterError, match="not a parameter"):
        C.validate_parameter("bridge", "hub_height_m", 80, "m", "user_provided")
    rw = C.validate_parameter("airport", "runways", [{"designator": "09/27", "true_heading_deg": 92.0, "length_m": 3000}], None, "public_source", "AIP")
    assert rw["value_json"][0]["true_heading_deg"] == 92.0
    with pytest.raises(C.ParameterError):
        C.validate_parameter("airport", "runways", [{"true_heading_deg": 360}], None, "user_provided")


# =============================================================================== THR-001
def series(var, vals, unit="degC", kind="model_output", start=T0, step_h=1, max_age=None):
    return T.SeriesInput(var, unit, [T.Point(start + timedelta(hours=step_h * i), v, kind) for i, v in enumerate(vals)], max_age_hours=max_age)


def th(**kw):
    base = dict(id="t1", name="Tmax", variable="air_temperature_2m", operator="above", limit=40.0, unit="degC",
                source_type="operator_defined", source_reference="Ops manual §4", applies_to="observed")
    return T.Threshold(**(base | kw))


def test_boundary_equal_is_not_exceedance():  # [behaviour]
    r = T.evaluate([th(approach_margin=2)], {"air_temperature_2m": series("air_temperature_2m", [38, 40, 40])}, now=T0 + timedelta(hours=3))
    assert r["overall"] == "approaching_limits"
    r = T.evaluate([th()], {"air_temperature_2m": series("air_temperature_2m", [38, 40, 39])}, now=T0 + timedelta(hours=3))
    assert r["overall"] == "within_limits"


def test_upper_lower_and_duration():  # [behaviour]
    s = {"air_temperature_2m": series("air_temperature_2m", [39, 41, 42, 39, 41, 39])}
    assert T.evaluate([th()], s, now=T0 + timedelta(hours=6))["overall"] == "threshold_exceeded"
    r = T.evaluate([th(min_duration_minutes=180)], s, now=T0 + timedelta(hours=6))
    assert r["overall"] == "approaching_limits" and r["results"][0]["exceedance_duration_minutes"] == 120
    r = T.evaluate([th(min_duration_minutes=120)], s, now=T0 + timedelta(hours=6))
    assert r["overall"] == "threshold_exceeded"
    low = th(operator="below", limit=0.0, name="Frost")
    assert T.evaluate([low], {"air_temperature_2m": series("air_temperature_2m", [2, -1])}, now=T0 + timedelta(hours=2))["overall"] == "threshold_exceeded"


def test_gap_breaks_duration_run():  # [behaviour]
    pts = [T.Point(T0 + timedelta(hours=h), 45.0, "model_output") for h in (0, 1, 5, 6)] + [T.Point(T0 + timedelta(hours=h), 30.0, "model_output") for h in (2, 3, 4)]
    s = {"air_temperature_2m": T.SeriesInput("air_temperature_2m", "degC", sorted(pts, key=lambda p: p.time), max_age_hours=None)}
    r = T.evaluate([th(min_duration_minutes=180)], s, now=T0 + timedelta(hours=7))
    assert r["overall"] == "approaching_limits"


def test_missing_stale_unit_mismatch():  # [behaviour]
    assert T.evaluate([th()], {}, now=T0)["overall"] == "insufficient_information"
    stale = {"air_temperature_2m": series("air_temperature_2m", [45], max_age=6)}
    r = T.evaluate([th()], stale, now=T0 + timedelta(hours=10))
    assert r["overall"] == "insufficient_information" and "stale" in r["results"][0]["reason"]
    mism = {"air_temperature_2m": series("air_temperature_2m", [45], unit="K")}
    assert "unit mismatch" in T.evaluate([th()], mism, now=T0)["results"][0]["reason"]
    nones = {"air_temperature_2m": series("air_temperature_2m", [None, None])}
    assert T.evaluate([th()], nones, now=T0)["overall"] == "insufficient_information"
    assert T.evaluate([], {}, now=T0)["reason"] == "no operational thresholds configured"


def test_multi_condition_group_and_forecast_lead_time():  # [behaviour]
    wind = th(id="w", name="Gust", variable="wind_gusts_10m", limit=20.0, unit="m/s", condition_group="g", applies_to="forecast")
    hot = th(id="h", name="Hot", condition_group="g", applies_to="forecast")
    s = {"wind_gusts_10m": series("wind_gusts_10m", [25, 25, 10], unit="m/s", kind="forecast", start=T0 + timedelta(hours=6)),
         "air_temperature_2m": series("air_temperature_2m", [35, 45, 45], kind="forecast", start=T0 + timedelta(hours=6))}
    r = T.evaluate([wind, hot], s, now=T0)
    res = r["results"][0]
    assert r["overall"] == "threshold_exceeded" and res["data_part"] == "forecast" and res["lead_time_hours"] == 7.0
    assert res["exceedance_duration_minutes"] == 60


def test_threshold_requires_source():  # [behaviour]
    with pytest.raises(ValueError, match="cite"):
        th(source_reference=" ")
    with pytest.raises(ValueError):
        th(source_type="typical_value")


# =============================================================================== drag
def test_drag_force_reference_value():  # [analytic] ½·3e-12·2.2·1000·7660² = 0.193 629 48 N
    r = D.drag(D.DragInputs(3e-12, 2.2, 1000.0, 420_000.0, 7660.0))
    assert r["force_N"] == pytest.approx(0.5 * 3e-12 * 2.2 * 1000 * 7660 ** 2, rel=1e-12)
    assert r["acceleration_m_s2"] == pytest.approx(r["force_N"] / 420_000, rel=1e-12)
    assert r["ballistic_coefficient_kg_m2"] == pytest.approx(420_000 / 2200)


def test_drag_dimensions():  # [analytic] [ρ][A][v²] = kg m⁻³ · m² · m² s⁻² = kg m s⁻² (N)
    d = D.dimension_check()
    assert d["force"] == d["newton"] and d["acceleration"] == d["m_s2"]


def test_drag_scaling_laws_and_sensitivity():  # [analytic] elasticities 1,1,1,2 (force) and −1 for mass (acceleration)
    base = D.DragInputs(1e-12, 2.2, 10.0, 500.0, 7600.0)
    s = D.sensitivity(base, perturbations=(1.0,))
    rows = {r["parameter"]: r for r in s["table"]}
    assert rows["density_kg_m3"]["force_ratio"] == pytest.approx(2.0)
    assert rows["v_rel_ms"]["error"]                       # 15.2 km/s is rejected as unbound
    s2 = D.sensitivity(base, perturbations=(0.2,))
    r2 = {r["parameter"]: r for r in s2["table"]}
    assert r2["v_rel_ms"]["force_ratio"] == pytest.approx(1.44)
    assert r2["mass_kg"]["acceleration_ratio"] == pytest.approx(1 / 1.2) and r2["mass_kg"]["force_ratio"] == pytest.approx(1.0)
    u = D.sensitivity(base, rel_uncertainty={"density_kg_m3": 0.3, "drag_coefficient": 0.1, "v_rel_ms": 0.01})
    assert u["acceleration_relative_uncertainty_1sigma"] == pytest.approx(math.sqrt(0.09 + 0.01 + 0.0004))


def test_corotation_and_king_hele():  # [analytic]
    r = np.array([D.R_EARTH + 400e3, 0, 0])
    v = np.array([0, 7670.0, 0])
    vr = D.relative_velocity(r, v)
    assert np.linalg.norm(v - vr) == pytest.approx(D.OMEGA_EARTH * (D.R_EARTH + 400e3), rel=1e-12)   # ≈ 494 m/s
    out = D.drag(D.DragInputs(3.725e-12, 2.2, 1.0, 100.0, D.circular_speed(400)), alt_km=400)
    a = D.R_EARTH + 400e3
    assert out["da_dt_m_per_day"] == pytest.approx(-3.725e-12 * 0.022 * math.sqrt(D.MU_EARTH * a) * 86400, rel=1e-12)
    assert out["da_dt_m_per_day"] < 0 and out["dP_dt_s_per_day"] < 0


def test_exponential_density_table_and_continuity():  # [analytic] Vallado Tab. 8-4 nodes
    assert D.exponential_density(400) == pytest.approx(3.725e-12)
    assert D.exponential_density(0) == pytest.approx(1.225)
    below = D.exponential_density(399.999)
    assert below == pytest.approx(D.exponential_density(400), rel=0.02)   # piecewise model: small step at nodes


def test_msis_physical_behaviour():  # [behaviour] density rises with F10.7 and Ap; falls with altitude
    t = [datetime(2024, 3, 20, 12)]
    lo = D.msis_density(t, [0], [0], [400], 70, 70, 4)[0]
    hi = D.msis_density(t, [0], [0], [400], 220, 220, 4)[0]
    storm = D.msis_density(t, [0], [0], [400], 220, 220, 200)[0]
    up = D.msis_density(t, [0], [0], [600], 220, 220, 4)[0]
    assert lo < hi < storm and up < hi
    assert 1e-13 < lo < 1e-11
    with pytest.raises(D.DragInputError):
        D.msis_density(t, [0], [0], [400], 20, 70, 4)


def test_drag_input_validation():  # [behaviour]
    with pytest.raises(D.DragInputError):
        D.drag(D.DragInputs(-1, 2.2, 1, 1, 7000))
    with pytest.raises(D.DragInputError, match="drag coefficient"):
        D.drag(D.DragInputs(1e-12, 9, 1, 1, 7000))


# =============================================================================== EXP-S01
def omm(name, nid, mm, ecc, inc):
    return {"OBJECT_NAME": name, "OBJECT_ID": "X", "EPOCH": "2026-06-01T00:00:00", "MEAN_MOTION": mm, "ECCENTRICITY": ecc,
            "INCLINATION": inc, "RA_OF_ASC_NODE": 10, "ARG_OF_PERICENTER": 270, "MEAN_ANOMALY": 0, "EPHEMERIS_TYPE": 0,
            "CLASSIFICATION_TYPE": "U", "NORAD_CAT_ID": nid, "ELEMENT_SET_NO": 999, "REV_AT_EPOCH": 1, "BSTAR": 0.0001,
            "MEAN_MOTION_DOT": 0, "MEAN_MOTION_DDOT": 0}


@pytest.mark.parametrize("rec,cls", [(omm("ISS-like (SYNTHETIC)", 90001, 15.5, 0.0004, 51.6), "LEO"),
                                     (omm("GPS-like (SYNTHETIC)", 90002, 2.0056, 0.01, 55.0), "MEO"),
                                     (omm("GEO-like (SYNTHETIC)", 90003, 1.00274, 0.0002, 0.05), "GEO"),
                                     (omm("Molniya-like (SYNTHETIC)", 90004, 2.006, 0.74, 63.4), "HEO")])
def test_orbit_classification(rec, cls):  # [synthetic]
    from aether_engines.orbital_mechanics import propagation as orb
    o = orb.objects_from_omm([rec])[0][0]
    p = orb.orbital_parameters(o)
    assert O.classify_orbit(p["perigee_altitude_km"], p["apogee_altitude_km"], p["period_min"], p["eccentricity"], p["inclination_deg"])["class"] == cls


def test_orbital_exposure_abstains_without_spacecraft_parameters():  # [behaviour]
    from aether_engines.orbital_mechanics import propagation as orb
    o = orb.objects_from_omm([omm("LEO (SYNTHETIC)", 90005, 15.2, 0.001, 97.5)])[0][0]
    r = O.assess(o, T0, T0 + timedelta(hours=3), 600, spacecraft={"mass_kg": {"value": 500, "provenance": "user_provided"}},
                 drivers={"f107": 150, "f107a": 150, "ap": 15}, now=T0)
    assert r["drag"]["status"] == "insufficient_information" and set(r["drag"]["missing_parameters"]) == {"cross_section_m2", "drag_coefficient"}
    assert r["thermosphere"]["min"] > 0 and "not observed tracking" in r["propagation"]["nature"]
    assert r["space_weather"]["label"] == "general_space_weather_context"
    geo = orb.objects_from_omm([omm("GEO (SYNTHETIC)", 90006, 1.00274, 0.0002, 0.05)])[0][0]
    rg = O.assess(geo, T0, T0 + timedelta(hours=1), 600, now=T0)
    assert rg["drag"]["status"] == "not_applicable"


def test_space_weather_correlation():  # [synthetic]
    tl = [{"time": (T0 + timedelta(hours=h)).isoformat(), "altitude_km": 400.0, "latitude": 0, "longitude": 0} for h in range(6)]
    kp = [(T0 + timedelta(hours=3 * i), v) for i, v in enumerate([3.0, 7.67])]
    c = O.correlate(tl, kp=kp, protons=[(T0 + timedelta(hours=2), 150.0)])
    assert c["summary"]["max_kp"] == 7.67 and c["summary"]["noaa_g"] == 3 and c["summary"]["noaa_s"] == "S2"


# =============================================================================== EXP-E01
def sample(lon, lat, glon, glat, temps, kind_split=3):
    vals = [(T0 + timedelta(hours=i), v, "model_output" if i < kind_split else "forecast") for i, v in enumerate(temps)]
    return E.SampleSeries(lon, lat, glon, glat, {"air_temperature_2m": vals}, {"air_temperature_2m": "degC"}, "SYNTHETIC test source", "0.25°")


def test_terrestrial_exposure_extended_asset():  # [synthetic]
    geom = LineString([(75.0, 26.0), (75.5, 26.0)])
    s = [sample(75.0, 26.0, 75.0, 26.0, [30, 31, 32, 35, 41]), sample(75.1, 26.0, 75.0, 26.0, [30, 31, 32, 35, 41]),
         sample(75.5, 26.0, 75.5, 26.0, [33, 34, 36, 38, 39])]
    now = T0 + timedelta(hours=2, minutes=30)
    r = E.assess({"id": "a", "name": "Road", "category": "highway"}, geom, s, ["air_temperature_2m", "fire_proximity"], "test",
                 fires=[(75.25, 26.05, {"frp": 5})], fire_radius_m=10_000, now=now)
    v = r["variables"]["air_temperature_2m"]
    assert r["sampling"]["duplicates_removed"] == 1
    assert v["current"]["spatial"]["max"] == 36 and v["forecast"]["max"]["value"] == 41 and v["forecast"]["max"]["point"] == 0
    assert r["fire_proximity"]["detections_within_radius"] == 1
    ws = E.worst_case_series("air_temperature_2m", s, "max")
    assert [p.value for p in ws.points] == [33, 34, 36, 38, 41]


def test_runway_components():  # [analytic]
    c = E.runway_wind_components(10, 270, 270)
    assert c["headwind_ms"] == pytest.approx(10) and c["crosswind_ms"] == pytest.approx(0, abs=1e-12)
    c = E.runway_wind_components(10, 270, 0)       # wind from the left of a northbound runway
    assert c["crosswind_ms"] == pytest.approx(-10) and c["headwind_ms"] == pytest.approx(0, abs=1e-12)
    c = E.runway_wind_components(10, 300, 270)
    assert c["headwind_ms"] == pytest.approx(10 * math.cos(math.radians(30)))


def test_historical_summary_trend_requires_ten_years():  # [synthetic]
    days = [(datetime(2000, 1, 1, tzinfo=UTC) + timedelta(days=i), 25 + 0.001 * i) for i in range(365 * 12)]
    h = E.historical_summary("air_temperature_2m", days, "degC", "SYNTHETIC")
    assert h["trend"]["theil_sen_per_decade"] == pytest.approx(0.001 * 3652.5, rel=0.02)
    short = E.historical_summary("air_temperature_2m", days[:400], "degC", "SYNTHETIC")
    assert "requires" in short["trend"]["note"]


def test_explanation_lists_missing_parameters_and_never_invents():  # [behaviour]
    geom = Point(71.9, 27.0)
    s = [sample(71.9, 27.0, 71.9, 27.0, [40, 41, 42, 44, 46])]
    ex = E.assess({"id": "a", "name": "Reference solar farm (HYPOTHETICAL)", "category": "solar_farm"}, geom, s, ["air_temperature_2m"], "point",
                  now=T0 + timedelta(hours=2, minutes=30))
    thr = T.evaluate([th(limit=45.0, applies_to="forecast")], {"air_temperature_2m": E.worst_case_series("air_temperature_2m", s, "max", None)},
                     now=T0 + timedelta(hours=2, minutes=30))
    out = X.explain_terrestrial({"name": "Ref", "category": "solar_farm"}, ex, thr, [{"key": "capacity_mw_dc", "provenance": "user_provided"}])
    assert out["headline"].startswith("A configured operational threshold was exceeded")
    assert "module_temp_coefficient_pct_per_c" in out["sections"]["parameters_missing"]
    assert "capacity_mw_dc" not in out["sections"]["parameters_missing"]
    assert any("temperature coefficient" in s for s in out["sections"]["investigate"])


# =============================================================================== vulnerability
def test_vulnerability_exposure_only_by_default():  # [behaviour]
    r = V.evaluate([{"id": "v", "hazard_type": "wind", "exposure_variable": "wind_gusts_10m", "consequence_category": "physical_damage",
                     "fragility": {"form": "lognormal", "median": 40, "beta": 0.3, "unit": "m/s"}, "validated": False}],
                   {"wind_gusts_10m": (35.0, "m/s")})
    assert r["mode"] == "exposure_only"


def test_vulnerability_validated_curve():  # [analytic] Φ(ln(40/40)/0.3) = 0.5
    rec = {"id": "v", "hazard_type": "wind", "exposure_variable": "wind_gusts_10m", "consequence_category": "physical_damage",
           "fragility": {"form": "lognormal", "median": 40, "beta": 0.3, "unit": "m/s", "damage_state": "DS2"}, "validated": True,
           "references": "Test reference (SYNTHETIC)", "provenance": "public_source"}
    assert not V.validate_record(rec)
    r = V.evaluate([rec], {"wind_gusts_10m": (40.0, "m/s")})
    assert r["mode"] == "conditional_fragility" and r["results"][0]["p_exceed_damage_state"] == pytest.approx(0.5)
    assert V.evaluate([rec], {"wind_gusts_10m": (40.0, "km/h")})["results"][0]["mode"] == "insufficient_information"


def test_database_seed_matches_classification():  # [behaviour] seed is generated from the classification module
    import importlib.util
    from pathlib import Path
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("gen", root / "scripts" / "generate_infrastructure_seed.py")
    gen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gen)
    assert (root / "database" / "seeds" / "0003_phase3_infrastructure_catalogue.sql").read_text() == gen.main()
