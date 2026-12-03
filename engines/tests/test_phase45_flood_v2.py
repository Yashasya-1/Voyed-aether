"""Offline SOFTWARE test of the Phase 4.5 FLD-001 v2 experiment with SYNTHETIC chips (no network).
It proves the pipeline (reproduction, RTC-domain matching, domain-shift measurement, validation-only selection,
leave-one-event-out, hold-out, artefact + input schema, promotion criteria) runs and is internally consistent.
It says nothing about real-data skill."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pytest
import rasterio
from aether_engines.earth_ai import s1_preprocessing as pp
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[2]
EVENTS = ["Bolivia", "India", "Paraguay", "Sri-Lanka", "Ghana", "Mekong", "Spain"]
N = 64


def _load():
    sys.path.insert(0, str(ROOT / "scripts" / "experiments"))
    spec = importlib.util.spec_from_file_location("fld001_v2", ROOT / "scripts" / "experiments" / "fld001_v2.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write(path: Path, arr: np.ndarray, dtype: str, tr):
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", width=arr.shape[-1], height=arr.shape[-2], count=arr.shape[0] if arr.ndim == 3 else 1,
                       dtype=dtype, crs="EPSG:4326", transform=tr) as d:
        d.write(arr if arr.ndim == 3 else arr[None])


@pytest.fixture
def world(tmp_path, monkeypatch):
    mod = _load()
    rd = mod.rd
    rng = np.random.default_rng(0)
    data = tmp_path / "data"
    objs = {"S1Hand": [], "LabelHand": [], "JRCWaterHand": []}
    grd = {}
    feats = []
    for ei, e in enumerate(EVENTS):
        for k in range(2):
            chip = f"{e}_{k}"
            tr = from_origin(10 + ei, 20 + k * 0.1, 8.98e-5, 8.98e-5)
            truth = np.zeros((N, N), np.int16)
            truth[10:40, 5 + 6 * k:35 + 6 * k] = 1
            truth[0] = -1
            jrc = np.zeros((N, N), np.int16)
            jrc[10:14, 5:20] = 1
            vh = np.where(truth == 1, -24.0, -14.0) + rng.normal(0, 1.5, truth.shape)
            vv = vh + 7 + rng.normal(0, 1, truth.shape)
            _write(data / "S1Hand" / f"{chip}_S1Hand.tif", np.stack([vv, vh]).astype(np.float32), "float32", tr)
            _write(data / "LabelHand" / f"{chip}_LabelHand.tif", truth, "int16", tr)
            _write(data / "JRCWaterHand" / f"{chip}_JRCWaterHand.tif", jrc, "int16", tr)
            grd[(round(tr.c, 6), round(tr.f, 6))] = (vv.astype(np.float32), vh.astype(np.float32), truth)
            for L in objs:
                objs[L].append({"name": f"v1.1/data/flood_events/HandLabeled/{L}/{chip}_{L}.tif", "size": "1", "md5Hash": "x"})
        feats.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[10 + ei - 1, 18], [10 + ei + 2, 18], [10 + ei + 2, 22], [10 + ei - 1, 22], [10 + ei - 1, 18]]]},
                      "properties": {"location": e, "s1_date": "2019-09-17", "rel_orbit_num": 7}})

    def onto_grid(href, tr, shape, dst_crs="EPSG:4326", resampling="bilinear", src_nodata=None):
        vv, vh, truth = grd[(round(tr.c, 6), round(tr.f, 6))]
        if "/vv" in href:
            return np.power(10.0, (vv + 1.0) / 10).astype(np.float32)       # RTC = GRD + 1 dB (synthetic shift)
        if "/vh" in href:
            return np.power(10.0, (vh + 1.0) / 10).astype(np.float32)
        if "dem" in href:
            return np.where(truth == 1, 100.0, 105.0).astype(np.float32) + rng.normal(0, 0.2, shape).astype(np.float32)
        return np.where(truth == 1, 80.0, 40.0).astype(np.float32)          # WorldCover

    def search(coll, bbox, start, end, limit=50):
        if coll == "sentinel-1-rtc":
            return [{"id": "S1A_fake", "properties": {"datetime": "2019-09-17T06:00:00Z", "sat:relative_orbit": 7},
                     "assets": {"vv": {"href": "https://x/vv"}, "vh": {"href": "https://x/vh"}}}]
        return [{"id": coll, "properties": {}, "assets": {"data": {"href": "https://x/dem"}, "map": {"href": "https://x/lc"}}}]

    monkeypatch.setattr(rd, "list_layer", lambda L: objs[L])
    monkeypatch.setattr(rd, "download", lambda objects, dest: [Path(dest) / Path(o["name"]).name for o in objects])
    monkeypatch.setattr(rd, "fetch_metadata", lambda dest: {"type": "FeatureCollection", "features": feats})
    monkeypatch.setattr(rd, "pc_search", search)
    monkeypatch.setattr(rd, "pc_signed", lambda href, coll: href)
    monkeypatch.setattr(rd, "read_onto_grid", onto_grid)
    monkeypatch.setattr(mod, "PHASE4_LOGISTIC_TEST_IOU", None)   # synthetic run: C1 compares against itself below
    return mod, data, tmp_path


def test_v2_pipeline_offline(world):
    mod, data, tmp = world
    exp = mod.Experiment(tmp / "runs", "fld001_v2_offline", {}, 1)
    out = mod.run(exp, data, ["grd", "rtc"], reproduce=False, max_chips=None, px_per_class=150, want_landcover=True)
    for d in ("grd", "rtc"):
        r = out[d]
        assert r["retrieval"]["chips_available"] == 14
        sel = r["selection"]
        assert sel["selected"].split("|")[0] in mod.ALGOS and set(sel["validation_table"]) >= {mod.BASELINE, "fixed_threshold_vh_lee"}
        lo = r["loeo"]["methods"]
        assert set(lo["candidate"]["per_event"]) == set(EVENTS)                  # every event held out once
        assert lo["candidate"]["pooled"]["iou"] > 0.7
        assert r["loeo"]["candidate_vs_baseline"]["n"] == len(EVENTS)
        f = lo["candidate"]["pooled"]
        assert f["csi"] == f["iou"] and 0 <= f["fpr"] <= 1 and f["flood_only_iou"] is not None and f["area_ratio"] > 0
        assert r["artefact"]["input_schema"]["accepted_sources"] == [mod.SOURCE[d]]
        assert "built-up" not in r["loeo"]["landcover"]["candidate"] and r["loeo"]["landcover"]["candidate"]
    # the synthetic RTC is GRD + 1 dB: the measured domain shift must say so
    sh = out["rtc"]["domain_shift"]
    assert abs(sh["vh_median_db"] - 1.0) < 0.05 and abs(sh["vv_median_db"] - 1.0) < 0.05
    # GRD-trained artefacts must be refused for operational (RTC) input; RTC-trained ones accepted
    assert out["grd"]["artefact"]["operational_compatibility_violations"]
    assert out["rtc"]["artefact"]["operational_compatibility_violations"] == []
    pr = out["promotion"]
    assert set(pr["criteria"]) == {f"C{i}_{n}" for i, n in enumerate(["reproduction", "operational_domain", "beats_baseline", "generalises",
                                                                        "area_bias", "holdout", "compute", "provenance"], 1)}
    assert pr["criteria"]["C1_reproduction"]["pass"] is False and pr["all_pass"] is False   # reproduction not run → cannot promote
    assert pr["criteria"]["C8_provenance"]["pass"] is True
    json.dumps(out, default=float)                                                         # serialisable


def test_rtc_chip_without_acquisition_is_reported_not_filled(world, monkeypatch):
    mod, data, tmp = world
    monkeypatch.setattr(mod.rd, "pc_search", lambda *a, **k: [])
    exp = mod.Experiment(tmp / "runs", "fld001_v2_noacq", {}, 1)
    out = mod.run(exp, data, ["rtc"], reproduce=False, max_chips=None, px_per_class=100, want_landcover=False)
    r = out["rtc"]
    assert r["retrieval"]["chips_available"] == 0 and r["status"].startswith("blocked")
    assert all("no sentinel-1-rtc item" in v for v in r["retrieval"]["failures"].values())
    assert out["promotion"]["criteria"]["C2_operational_domain"]["pass"] is False


def test_preprocessing_compatibility_rules():
    grd_schema = pp.model_input_schema(["s1-grd-gee-sigma0-db/1"])
    rtc_in = pp.InputDescriptor("s1-rtc-pc-gamma0-linear/1", ("VV", "VH"), 10.0)
    v = pp.check_compatibility(grd_schema, rtc_in)
    assert any("gamma0_terrain_flattened" in x for x in v)
    rtc_schema = pp.model_input_schema(["s1-rtc-pc-gamma0-linear/1"])
    assert pp.check_compatibility(rtc_schema, rtc_in) == []
    assert any("missing polarisation" in x for x in pp.check_compatibility(rtc_schema, pp.InputDescriptor("s1-rtc-pc-gamma0-linear/1", ("VH",), 10.0)))
    assert any("pixel spacing" in x for x in pp.check_compatibility(rtc_schema, pp.InputDescriptor("s1-rtc-pc-gamma0-linear/1", ("VV", "VH"), 40.0)))
    assert pp.check_compatibility({}, rtc_in)                                     # undeclared schema → never applied
    lin = np.array([[0.01, -32768.0, 0.0, 1e-9]], np.float32)
    db = pp.standardise(lin, "s1-rtc-pc-gamma0-linear/1")
    assert db[0, 0] == pytest.approx(-20.0) and np.isnan(db[0, 1:]).all()      # nodata, zero and implausible → NaN
    assert pp.standardise(np.array([-20.0]), "s1-grd-gee-sigma0-db/1")[0] == -20.0   # dB source is not converted twice
    assert pp.flat_terrain_sigma0_from_gamma0_db(np.array([0.0]), 60.0)[0] == pytest.approx(10 * np.log10(0.5), abs=1e-4)
