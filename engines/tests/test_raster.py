"""Raster engine tests with SIMULATED rasters generated in a temp directory."""
import numpy as np
import pytest

rasterio = pytest.importorskip("rasterio")
from aether_engines.earth_observation import raster as R  # noqa: E402
from affine import Affine  # noqa: E402

# UTM 43N tile near Delhi: 600 m × 600 m at 10 m
ORIGIN_X, ORIGIN_Y = 710_000.0, 3_170_000.0


def write_band(path, arr, res=10.0, crs="EPSG:32643", nodata=0):
    t = Affine(res, 0, ORIGIN_X, 0, -res, ORIGIN_Y)
    with rasterio.open(path, "w", driver="GTiff", height=arr.shape[0], width=arr.shape[1], count=1, dtype=arr.dtype, crs=crs, transform=t, nodata=nodata) as d:
        d.write(arr, 1)


@pytest.fixture
def s2_item(tmp_path):
    h = w = 60
    red = np.full((h, w), 1500, "uint16")      # with offset -0.1 → 0.05 reflectance
    nir = np.full((h, w), 5000, "uint16")      # → 0.40
    green = np.full((h, w), 1800, "uint16")    # → 0.08
    red[:, :10] = 0                            # nodata stripe
    scl = np.full((h // 2, w // 2), 4, "uint8")
    scl[:5, :] = 9                             # high-probability cloud in the top 10 rows at 10 m
    for name, arr in (("red", red), ("nir", nir), ("green", green)):
        write_band(tmp_path / f"{name}.tif", arr)
    write_band(tmp_path / "scl.tif", scl, res=20.0, nodata=0)
    lon0, lat0 = R.transform_points([ORIGIN_X], [ORIGIN_Y - 600], "EPSG:32643", "EPSG:4326")
    lon1, lat1 = R.transform_points([ORIGIN_X + 600], [ORIGIN_Y], "EPSG:32643", "EPSG:4326")
    item = {"id": "SIMULATED_S2", "datetime": "2025-12-15T05:20:00Z", "cloud_cover": 3.0,
            "assets": {n: {"href": str(tmp_path / f"{n}.tif"), "scale": 1e-4, "offset": -0.1} for n in ("red", "nir", "green")}}
    item["assets"]["scl"] = {"href": str(tmp_path / "scl.tif")}
    return item, (float(lon0[0]) + 1e-4, float(lat0[0]) + 1e-4, float(lon1[0]) - 1e-4, float(lat1[0]) - 1e-4)


def test_utm_central_meridian_exact():
    x, y = R.transform_points([75.0], [0.0], "EPSG:4326", "EPSG:32643")   # UTM 43N central meridian
    assert x[0] == pytest.approx(500000.0, abs=1e-6) and y[0] == pytest.approx(0.0, abs=1e-6)


def test_roundtrip_transform():
    x, y = R.transform_points([77.2], [28.6], "EPSG:4326", "EPSG:32643")
    lon, lat = R.transform_points(x, y, "EPSG:32643", "EPSG:4326")
    assert lon[0] == pytest.approx(77.2, abs=1e-9) and lat[0] == pytest.approx(28.6, abs=1e-9)


def test_indices_known_values():
    assert R.ndvi(np.array([0.4]), np.array([0.05]))[0] == pytest.approx(0.35 / 0.45)
    assert R.ndwi_mcfeeters(np.array([0.08]), np.array([0.4]))[0] == pytest.approx(-0.32 / 0.48)
    assert np.isnan(R.ndvi(np.array([0.0]), np.array([0.0]))[0])                 # 0/0 → missing, not 0


def test_clip_scale_nodata(s2_item):
    item, bbox = s2_item
    r = R.read_window(item["assets"]["red"]["href"], bbox, scale=1e-4, offset=-0.1)
    assert np.nanmax(r.data) == pytest.approx(0.05, abs=1e-6)
    assert np.isnan(r.data[:, :5]).all()                                         # nodata stripe → NaN
    assert r.crs == "EPSG:32643"


def test_window_limit(s2_item):
    item, bbox = s2_item
    with pytest.raises(ValueError):
        R.read_window(item["assets"]["red"]["href"], bbox, max_pixels=100)


def test_alignment_and_scl_masking(s2_item):
    item, bbox = s2_item
    red = R.read_window(item["assets"]["red"]["href"], bbox)
    scl = R.align_to(R.read_window(item["assets"]["scl"]["href"], bbox), red)
    assert scl.data.shape == red.data.shape
    mask = R.scl_valid_mask(scl.data)
    # Edge pixels not covered by the 20 m SCL window become NaN → masked (unknown quality is never treated as clear).
    assert not mask[:8, 20:].any() and mask[20:-2, 20:-2].all()               # cloud rows masked, vegetation kept


def test_reproject_and_resample(s2_item):
    item, bbox = s2_item
    r = R.read_window(item["assets"]["nir"]["href"], bbox, scale=1e-4, offset=-0.1)
    g = R.reproject(r, "EPSG:4326")
    w, s, e, n = g.bounds()
    assert 77.0 < w < e < 78.0 and 28.0 < s < n < 29.0
    assert np.nanmean(g.data) == pytest.approx(0.40, abs=1e-4)                  # uniform field preserved
    c = R.resample(r, 2.0)
    assert c.data.shape == (r.data.shape[0] // 2, r.data.shape[1] // 2)


def test_process_s2_pipeline(s2_item, tmp_path):
    item, bbox = s2_item
    meta = R.process_s2_indices(item, bbox, str(tmp_path / "out"))
    ndvi = meta["results"]["ndvi"]["stats"]
    assert ndvi["mean"] == pytest.approx(0.35 / 0.45, abs=1e-4)
    assert 0 < ndvi["missing_pct"] < 100                                        # cloud + nodata excluded, not zero-filled
    assert "cloud (high prob.)" in meta["quality"]["scl_class_pct"]
    assert (tmp_path / "out" / "SIMULATED_S2_ndvi.png").exists() and (tmp_path / "out" / "SIMULATED_S2_ndwi.tif").exists()
    md = R.metadata(str(tmp_path / "out" / "SIMULATED_S2_ndvi.tif"))
    assert md["crs"] == "EPSG:4326"


def test_netcdf_hdf5_zarr_roundtrip(tmp_path):
    xr = pytest.importorskip("xarray")
    ds = xr.Dataset({"t2m": (("lat", "lon"), np.arange(6, dtype="float32").reshape(2, 3))}, coords={"lat": [10.0, 11.0], "lon": [70.0, 71.0, 72.0]},
                    attrs={"title": "SIMULATED"})
    ds.to_netcdf(tmp_path / "a.nc", engine="h5netcdf")
    ds.to_zarr(tmp_path / "a.zarr")
    assert R.metadata(str(tmp_path / "a.nc"))["variables"] == ["t2m"]
    assert R.metadata(str(tmp_path / "a.zarr"))["dims"] == {"lat": 2, "lon": 3}
    import h5py
    with h5py.File(tmp_path / "b.h5", "w") as f:
        f["precip"] = np.ones((3, 3))
    assert R.read_hdf5_dataset(str(tmp_path / "b.h5"), "precip").sum() == 9


def test_grib_roundtrip(tmp_path):
    eccodes = pytest.importorskip("eccodes")
    pytest.importorskip("cfgrib")
    gid = eccodes.codes_grib_new_from_samples("regular_ll_sfc_grib2")
    eccodes.codes_set_values(gid, np.full(eccodes.codes_get(gid, "numberOfValues"), 288.15))
    with open(tmp_path / "t.grib2", "wb") as f:
        eccodes.codes_write(gid, f)
    eccodes.codes_release(gid)
    md = R.metadata(str(tmp_path / "t.grib2"))
    assert md["format"] == "GRIB" and md["variables"]
    ds = R.open_gridded(str(tmp_path / "t.grib2"))
    var = list(ds.data_vars)[0]
    assert float(ds[var].mean()) == pytest.approx(288.15, abs=1e-3)
