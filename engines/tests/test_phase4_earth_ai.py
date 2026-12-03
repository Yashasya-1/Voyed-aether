"""Phase 4 Earth AI engine tests. All inputs here are SYNTHETIC or analytic references (software testing);
real-data evaluation lives in scripts/experiments and docs/phase4."""

from __future__ import annotations

import json
import math
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from aether_engines.earth_ai import atmosphere as atm
from aether_engines.earth_ai import change as chg
from aether_engines.earth_ai import cyclone as cyc
from aether_engines.earth_ai import datasets as ds
from aether_engines.earth_ai import drought as drt
from aether_engines.earth_ai import explain as ex
from aether_engines.earth_ai import flood as fld
from aether_engines.earth_ai import forecasting as prd
from aether_engines.earth_ai import fusion as fus
from aether_engines.earth_ai import hazard_exposure as hx
from aether_engines.earth_ai import heatwave as htw
from aether_engines.earth_ai import hydrology as hyd
from aether_engines.earth_ai import metrics as mt
from aether_engines.earth_ai import model_registry as mr
from aether_engines.earth_ai import wildfire as fir
from aether_engines.geospatial import geo001
from aether_engines.thresholds import thr001
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point, box, mapping

RNG = np.random.default_rng(7)


# ============================================================================ metrics
def test_contingency_scores_known_values():
    t = np.array([1, 1, 1, 0, 0, 0, 0, 1])
    p = np.array([1, 1, 0, 1, 0, 0, 0, 1])
    s = mt.categorical_scores(t, p)
    assert (s["tp"], s["fp"], s["fn"], s["tn"]) == (3, 1, 1, 3)
    assert s["precision"] == pytest.approx(0.75) and s["recall"] == pytest.approx(0.75)
    assert s["iou"] == pytest.approx(3 / 5) and s["csi"] == s["iou"]
    assert s["far"] == pytest.approx(0.25) and s["pofd"] == pytest.approx(0.25)
    assert s["frequency_bias"] == pytest.approx(1.0)


def test_scores_ignore_invalid_and_report_area():
    t = np.array([1, 0, np.nan, 1])
    p = np.array([1, 1, 1, 0])
    s = mt.categorical_scores(t, p, pixel_area_m2=100.0)
    assert s["n"] == 3 and s["reference_area_km2"] == pytest.approx(200e-6) and s["area_error_km2"] == pytest.approx(0)


def test_average_precision_perfect_and_random():
    y = np.array([1, 1, 0, 0])
    assert mt.average_precision(y, np.array([0.9, 0.8, 0.2, 0.1])) == pytest.approx(1.0)
    assert mt.average_precision(y, np.array([0.1, 0.2, 0.8, 0.9])) < 0.6


def test_crps_ensemble_matches_bruteforce_and_gaussian_integral():
    x = RNG.normal(size=(20, 15))
    y = RNG.normal(size=20)
    brute = np.mean(np.abs(x - y[:, None]), 1) - 0.5 * np.mean(np.abs(x[:, :, None] - x[:, None, :]), (1, 2))
    assert np.allclose(mt.crps_ensemble(x, y), brute)
    from scipy.integrate import quad
    from scipy.stats import norm
    num = quad(lambda z: (norm.cdf(z, 1.0, 2.0) - (z >= 0.3)) ** 2, -30, 30, points=[0.3])[0]
    assert mt.crps_gaussian(1.0, 2.0, 0.3) == pytest.approx(num, rel=1e-6)


def test_brier_reliability_and_coverage():
    p = RNG.uniform(size=20000)
    y = RNG.uniform(size=20000) < p          # perfectly calibrated by construction
    assert mt.reliability(p, y)["ece"] < 0.02
    b = mt.brier(p, y)
    assert b["brier_skill_score"] > 0.2
    assert mt.interval_coverage([0, 1, 2, 3], [-1, 0, 2.5, 2], [1, 2, 3, 4])["coverage"] == pytest.approx(0.75)


def test_block_bootstrap_needs_groups():
    assert mt.block_bootstrap(lambda i: 1.0, ["a"])["interval"] is None
    r = mt.block_bootstrap(mt.pooled_scores_by_group([{"tp": 5, "fp": 1, "fn": 1}, {"tp": 1, "fp": 5, "fn": 5}]), ["a", "b"], 200)
    assert r["interval"][0] <= r["interval"][1]


# ============================================================================ datasets / leakage
def test_group_split_detects_leakage_and_unknown_groups():
    s = ds.group_split(["A", "A", "B", "C", "D"], ["B"], ["C"])
    assert s.train == ["A", "D"] and s.role_of("C") == "test"
    with pytest.raises(ValueError):
        ds.group_split(["A", "B"], ["X"], ["B"])
    with pytest.raises(ds.LeakageError):
        ds.assert_no_leakage(ds.Split(["A", "B"], ["C"], ["B"], "bad"))


def test_temporal_split_embargo():
    t0 = datetime(2024, 1, 1)
    times = [t0 + timedelta(days=i) for i in range(100)]
    m = ds.temporal_split(times, t0 + timedelta(days=50), t0 + timedelta(days=75), timedelta(days=3))
    tr, va, te = (np.flatnonzero(m[k]) for k in ("train", "validation", "test"))
    assert tr.max() == 49 and va.min() == 53 and va.max() == 74 and te.min() == 78
    assert not (m["train"] & m["test"]).any()


def test_spatial_block_split_has_buffers_between_roles():
    lab = ds.spatial_block_split((256, 256), 64, buffer=4, seed=1)
    assert set(np.unique(lab)) <= {-1, 0, 1, 2} and (lab == -1).any()
    # no train pixel touches a test pixel horizontally
    a, b = lab[:, :-1], lab[:, 1:]
    assert not np.any(((a == 0) & (b == 2)) | ((a == 2) & (b == 0)))


def test_dataset_version_hash_changes_with_content(tmp_path: Path):
    f = tmp_path / "x.bin"
    f.write_bytes(b"abc")
    v1 = ds.build_version("d", "D", [(f, "data", "g")], source="s", licence="l", citation="c", real_data=False)
    f.write_bytes(b"abd")
    v2 = ds.build_version("d", "D", [(f, "data", "g")], source="s", licence="l", citation="c", real_data=False)
    assert v1.version != v2.version and "SYNTHETIC" in v1.card_markdown()


def test_label_check():
    assert ds.label_check(np.array([-1, 0, 1, 1]), (0, 1), -1)["classes"]["1"] == 2
    with pytest.raises(ValueError):
        ds.label_check(np.array([0, 2]), (0, 1), -1)


# ============================================================================ model registry
def test_linear_artefact_roundtrip_and_tamper_detection(tmp_path: Path):
    art = mr.save_linear(tmp_path / "m.json", np.array([1.0, -2.0]), 0.5, ["a", "b"], "logistic")
    card = mr.ModelCard("m", "M", "0.1.0", "E", "o", "logistic", "trained", artefact=art)
    model = mr.load_artefact(card)
    assert model.predict_proba(np.array([[0.0, 0.0]]))[0] == pytest.approx(1 / (1 + math.exp(-0.5)))
    (tmp_path / "m.json").write_text((tmp_path / "m.json").read_text().replace("0.5", "0.6"))
    with pytest.raises(mr.UnsafeArtefact):
        mr.load_artefact(card)


def test_pickle_refused_and_skops_roundtrip(tmp_path: Path):
    from sklearn.ensemble import RandomForestClassifier
    p = tmp_path / "m.pkl"
    p.write_bytes(b"\x80\x04N.")
    card = mr.ModelCard("m", "M", "1", "E", "o", "rf", "trained", artefact={"path": str(p), "format": "pickle", "sha256": ds.sha256_file(p)})
    with pytest.raises(mr.UnsafeArtefact):
        mr.load_artefact(card)
    X, y = RNG.normal(size=(200, 3)), RNG.integers(0, 2, 200)
    rf = RandomForestClassifier(n_estimators=5, random_state=0).fit(X, y)
    art = mr.save_skops(tmp_path / "rf.skops", rf)
    loaded = mr.load_artefact(mr.ModelCard("rf", "RF", "1", "E", "o", "rf", "trained", artefact=art))
    assert np.array_equal(loaded.predict(X), rf.predict(X))


def test_registry_status_rules(tmp_path: Path):
    reg = mr.Registry(tmp_path / "r.json")
    c = reg.register(mr.ModelCard("a", "A", "0.1.0", "E", "o", "otsu", "experimental"))
    with pytest.raises(ValueError):
        reg.set_status(c.key, "validated_within_scope")
    with pytest.raises(ValueError):
        reg.register(mr.ModelCard("a", "A", "0.1.0", "E", "o", "otsu", "experimental"))
    reg.save()
    assert mr.Registry(tmp_path / "r.json").latest("a").version == "0.1.0"
    with pytest.raises(ValueError):
        mr.ModelCard("b", "B", "1", "E", "o", "x", "great")


# ============================================================================ flood
def _sar_scene(seed=0, water_db=-24.0, land_db=-14.0):
    r = np.random.default_rng(seed)
    truth = np.zeros((256, 256), bool)
    truth[60:200, 40:120] = True
    vh = np.where(truth, water_db, land_db) + r.normal(0, 1.5, truth.shape)
    vv = vh + 7 + r.normal(0, 1.0, truth.shape)
    return vv.astype(np.float32), vh.astype(np.float32), truth


def test_otsu_and_ki_on_bimodal_backscatter():
    _, vh, truth = _sar_scene()
    for fn in (fld.otsu, fld.kittler_illingworth):
        th = fn(vh)
        assert -22 < th < -16
    b = fld.bimodality(vh, fld.otsu(vh))
    assert b["bimodal"] and b["ashman_d"] > 4


def test_unimodal_scene_abstains():
    vh = RNG.normal(-15, 1.5, (128, 128)).astype(np.float32)
    r = fld.detect_sar(fld.SarInput(vh_db=vh), split_based=False)
    assert r["status"] == "abstained" and "bimodal" in r["reason"]


def test_detect_sar_recovers_water_and_change_classes():
    vv, vh, truth = _sar_scene()
    r = fld.detect_sar(fld.SarInput(vv_db=vv, vh_db=vh))
    assert r["status"] == "ok"
    s = mt.categorical_scores(truth, np.isin(r["classes"], (1, 2, 3)))
    assert s["iou"] > 0.9
    pre_vh = vh.copy()
    pre_vh[60:200, 40:80] = -14 + RNG.normal(0, 1.5, (140, 40))    # the left part was dry before
    r2 = fld.detect_sar(fld.SarInput(vh_db=vh), pre=fld.SarInput(vh_db=pre_vh.astype(np.float32)))
    c = r2["classes"]
    assert (c[100:180, 50:70] == fld.CLASS_FLOOD).mean() > 0.8
    assert (c[100:180, 90:110] == fld.CLASS_PERMANENT).mean() > 0.8


def test_hand_and_shadow_exclusions():
    vv, vh, truth = _sar_scene()
    hand = np.zeros(vh.shape)
    hand[:, 100:] = 40.0
    sl = np.zeros(vh.shape, bool)
    sl[:10] = True
    r = fld.detect_sar(fld.SarInput(vh_db=vh), hand_m=hand, shadow_layover=sl)
    assert (r["classes"][:, 100:] == fld.CLASS_EXCLUDED).all() and r["exclusions"]["hand_gt_15m"] > 0 and r["exclusions"]["shadow_layover"] > 0


def test_optical_indices_formulas():
    g, n, s1, s2, b = (np.array([v], np.float32) for v in (0.1, 0.05, 0.03, 0.02, 0.08))
    assert fld.ndwi(g, n)[0] == pytest.approx((0.1 - 0.05) / 0.15)
    assert fld.mndwi(g, s1)[0] == pytest.approx(0.07 / 0.13)
    assert fld.awei_nsh(g, n, s1, s2)[0] == pytest.approx(4 * 0.07 - (0.0125 + 0.055))
    assert fld.awei_sh(b, g, n, s1, s2)[0] == pytest.approx(0.08 + 0.25 - 1.5 * 0.08 - 0.005)
    assert fld.detect_optical({"green": g}, "mndwi")["status"] == "abstained"


def test_pixel_area_matches_geodesic_area_and_polygons():
    tr = from_origin(77.0, 29.0, 0.001, 0.001)
    a = fld.pixel_area_m2(tr, (1000, 1000), True)
    ref = geo001.area_m2(box(77.0, 28.0, 78.0, 29.0))
    assert a.sum() == pytest.approx(ref, rel=2e-3)
    m = np.zeros((50, 50), bool)
    m[10:20, 10:30] = True
    m[40, 40] = True
    fc = fld.polygons(m, tr, "EPSG:4326", min_pixels=4)
    assert len(fc["features"]) == 1 and fc["dropped_small_components"] == 1


def test_ml_classifier_factory():
    vv, vh, truth = _sar_scene()
    f = fld.sar_features(vv, vh).reshape(-1, len(fld.FEATURES))
    idx = RNG.choice(f.shape[0], 3000, replace=False)
    for kind in ("logistic", "random_forest", "gradient_boosting"):
        m = fld.make_classifier(kind, 0).fit(f[idx], truth.ravel()[idx])
        assert (m.predict(f[idx]) == truth.ravel()[idx]).mean() > 0.95


# ============================================================================ atmosphere
def test_bulk_shear_and_indicators():
    assert atm.bulk_shear(0, 0, 20, 270) == pytest.approx(20)
    assert atm.bulk_shear(10, 180, 10, 0) == pytest.approx(20)
    t0 = datetime(2026, 6, 1, tzinfo=UTC)
    rows = [{"time": t0 + timedelta(hours=h), "cape": 2500.0, "cin": -10.0, "wind_speed_10m": 3.0, "wind_direction_10m": 180.0,
             "wind_speed_500hPa": 18.0, "wind_direction_500hPa": 270.0, "pressure_msl": 1005.0 - 0.2 * h, "precipitation": 3.0} for h in range(30)]
    r = atm.indicators(rows, issue_time=t0)
    assert r["rows"][0]["convective_environment_screen"] is True
    assert r["rows"][5]["pressure_tendency_3h_hpa"] == pytest.approx(-0.6)
    assert r["rows"][0]["pressure_tendency_3h_hpa"] is None
    assert r["daily_rain"][0]["imd_category"] == "heavy" and r["daily_rain"][1]["complete_day"] is False


def _paired(n_days=400, bias=2.0, seed=0):
    r = np.random.default_rng(seed)
    valid = np.array([np.datetime64("2024-01-01T00") + np.timedelta64(h, "h") for h in range(0, 24 * n_days, 3)])
    hour = (valid - valid.astype("datetime64[D]")).astype(int)
    truth = 25 + 6 * np.sin(2 * np.pi * (hour - 9) / 24) + r.normal(0, 1, valid.size)
    fc = truth + bias + 1.5 * np.sin(2 * np.pi * hour / 24) + r.normal(0, 1.0, valid.size)
    pers = np.r_[np.nan * np.ones(8), truth[:-8]]
    n = valid.size
    return atm.PairedSet(valid - np.timedelta64(24, "h"), valid, np.full(n, "d1"), np.full(n, "S1"), fc, truth, pers)


def test_postprocessing_beats_biased_raw_on_later_period():
    ps = _paired()
    cut = np.datetime64("2024-10-01")
    tr, te = ps.subset(ps.valid < cut), ps.subset(ps.valid >= cut + np.timedelta64(3, "D"))
    pp = atm.PostProcessor(0).fit(tr)
    ev = atm.evaluate(pp.predict(te), te)
    assert ev["bias_corrected"]["mae"] < ev["raw"]["mae"]
    assert ev["linear_mos"]["mae"] < ev["raw"]["mae"]
    assert 0.6 < ev["interval_10_90"]["coverage"] < 0.95
    sup = atm.supported_leads({"d1": ev}, "linear_mos")
    assert sup["supported"] == ["d1"]


def test_postprocessing_requires_enough_training_data():
    ps = _paired(n_days=10)
    with pytest.raises(ValueError):
        atm.PostProcessor().fit(ps.subset(np.arange(len(ps)) < 50))


def test_persistence_by_lead():
    t = np.array([np.datetime64("2024-01-01T00") + np.timedelta64(h, "h") for h in range(48)])
    obs = np.arange(48, dtype=float)
    r = atm.persistence_by_lead(t, obs, [1, 6])
    assert r[1]["mae"] == pytest.approx(1) and r[6]["mae"] == pytest.approx(6)


# ============================================================================ probabilistic framework
def test_forecast_record_rules():
    t = datetime(2026, 1, 1, tzinfo=UTC)
    rec = prd.ForecastRecord(t, t + timedelta(hours=36), "t2m", "°C", "m", "1", {"bbox": [0, 0, 1, 1]}, [{"source_id": "x"}], 20.0)
    assert rec.to_dict()["lead_time_hours"] == 36
    with pytest.raises(ValueError):
        prd.ForecastRecord(t, t - timedelta(hours=1), "t2m", "°C", "m", "1", {}, [])
    with pytest.raises(ValueError):
        prd.ForecastRecord(t, t, "p", "1", "m", "1", {}, [], 0.4, {"type": "calibrated_probability"})
    with pytest.raises(ValueError):
        prd.ForecastRecord(t, t, "p", "1", "m", "1", {}, [], 0.4, status="abstained")


def test_abstention_reasons_and_disagreement():
    now = datetime(2026, 1, 2, tzinfo=UTC)
    reasons = prd.abstention_checks({"rain": {"value": None, "time": None}, "t": {"value": 60.0, "time": now - timedelta(hours=30)}}, now,
                                    validated_ranges={"t": (-10, 50)}, disagreement=prd.model_disagreement({"gfs": 30.0, "ecmwf": 20.0}, 5.0),
                                    required=("rain",))
    assert len(reasons) == 4


def test_ensemble_summary_labels_fraction_uncalibrated():
    s = prd.ensemble_summary(np.arange(51.0), threshold=40)
    assert s["quantiles"]["p50"] == pytest.approx(25) and "not a probability" in s["member_fraction_beyond_threshold"]["label"]


def test_calibration_gate():
    r = np.random.default_rng(1)
    p = r.uniform(size=4000)
    y = (r.uniform(size=4000) < p ** 2).astype(int)     # raw probabilities over-forecast
    cal = prd.fit_isotonic(p[:2000], y[:2000], p[2000:], y[2000:], "cal-1")
    assert cal.usable and cal.apply(np.array([0.5]))[0] < 0.4
    assert prd.probability_or_abstain(0.5, None)["abstained"]
    small = prd.fit_isotonic(p[:100], y[:100], p[100:150], y[100:150], "cal-2")
    assert prd.probability_or_abstain(0.5, small)["abstained"]


def test_gev_requires_record_and_recovers_parameters():
    from scipy.stats import genextreme
    assert prd.gev_return_levels(np.arange(10.0))["status"] == "abstained"
    x = genextreme.rvs(-0.1, loc=100, scale=20, size=60, random_state=3)
    r = prd.gev_return_levels(x, n_boot=60)
    assert r["status"] == "ok" and 80 < r["location"] < 120
    assert r["return_levels"]["100"]["extrapolation"] is False and r["return_levels"]["100"]["ci95"][0] < r["return_levels"]["100"]["level"]


# ============================================================================ fusion
def test_alignment_never_fakes_resolution():
    grid = fus.Grid(77.0, 28.0, 77.1, 28.1, 0.001)
    coarse = fus.Layer("rain", np.array([[1.0, 2.0], [3.0, 4.0]]), from_origin(77.0, 28.1, 0.05, 0.05), "EPSG:4326", 5_000, None, "forecast", {"src": "nwp"})
    a = fus.align(coarse, grid)
    assert a.method == "nearest" and a.effective_resolution_m == 5_000 and len(np.unique(a.data[np.isfinite(a.data)])) <= 4
    fine = fus.Layer("water", (RNG.uniform(size=(1000, 1000)) > 0.5).astype(float), from_origin(77.0, 28.1, 0.0001, 0.0001), "EPSG:4326", 10,
                     None, "satellite_derived", {}, value_type="binary")
    b = fus.align(fine, grid)
    assert b.method.startswith("fraction") and 0.4 < np.nanmean(b.data) < 0.6


def test_temporal_selection_and_stack_audit():
    t = datetime(2026, 7, 1, 6, tzinfo=UTC)
    grid = fus.Grid(77.0, 28.0, 77.05, 28.05, 0.01)
    lay = lambda name, h, kind="satellite_derived": fus.Layer(name, np.ones((5, 5)), from_origin(77.0, 28.05, 0.01, 0.01), "EPSG:4326", 1000,  # noqa: E731
                                                            t + timedelta(hours=h), kind, {"id": name})
    st = fus.feature_stack({"sar": [lay("s1_a", -30), lay("s1_b", 5)], "optical": [lay("s2", 200)]}, grid, t, timedelta(hours=24))
    assert st["variables"] == ["s1_b"] and "optical" in st["excluded"] and st["audit"]["sar"]["offset_h"] == 5.0


def test_decision_and_bayesian_fusion():
    a = np.array([1.0, 1, 0, np.nan])
    b = np.array([1.0, 0, 0, 1])
    r = fus.decision_fusion({"a": a, "b": b}, "majority")
    assert r["fused"][0] == 1 and np.isnan(r["fused"][1]) and r["fused"][2] == 0 and r["fused"][3] == 1
    assert fus.bayesian_fusion({"a": a}, {}, 0.1)["status"] == "refused"
    post = fus.bayesian_fusion({"a": a, "b": b}, {"a": {"pod": 0.9, "pofd": 0.1}, "b": {"pod": 0.8, "pofd": 0.2}}, 0.1)["posterior"]
    assert post[0] > post[1] > post[2]


# ============================================================================ hazard exposure
def test_footprint_exposure_line_and_radius():
    flood = {"hazard_type": "flood", "features": {"type": "FeatureCollection", "features": [{"type": "Feature", "geometry": mapping(box(77.0, 28.0, 77.1, 28.1)), "properties": {}}]}}
    road = LineString([(76.95, 28.05), (77.25, 28.05)])
    r = hx.footprint_exposure("a1", "Road", road, flood)
    assert r["status"] == "intersects" and 0.25 < r["overlap"]["overlap_fraction"] < 0.4 and "not establish damage" in r["disclaimer"]
    near = hx.footprint_exposure("a2", "Plant", Point(77.13, 28.05), flood)
    assert near["status"] == "within_radius" and 2500 < near["distance_m"] < 3500


def test_forecast_exposure_arrival_time():
    now = datetime(2026, 5, 1, tzinfo=UTC)
    th = thr001.Threshold("t1", "heat", "air_temperature_2m", "above", 45.0, "°C", "operator_defined", "SOP-7", min_duration_minutes=60)
    pts = [thr001.Point(now + timedelta(hours=h), 40.0 + h * 0.5, "forecast") for h in range(1, 25)]
    s = {"air_temperature_2m": thr001.SeriesInput("air_temperature_2m", "°C", pts)}
    r = hx.forecast_exposure("a", "DC", [th], s, now, now)
    assert r["overall"] == "threshold_exceeded" and r["potential_arrival_time"].startswith("2026-05-01T11")


# ============================================================================ hydrology
def test_hydrology_valley_hand_and_accumulation():
    y, x = np.mgrid[0:60, 0:40]
    dem = np.abs(x - 20) * 1.0 + (60 - y) * 0.2 + 100.0     # V-valley draining to row 59
    dem[30, 20] -= 5                                         # a pit
    r = hyd.analyse_dem(dem, 30.0, 30.0, stream_threshold_km2=0.05)
    assert r["fill_changed_cells"] > 0
    assert r["streams"][50, 20] and not r["streams"][50, 2]
    assert r["hand_m"][50, 20] == pytest.approx(0, abs=1e-6) and r["hand_m"][50, 30] > r["hand_m"][50, 24] > 0
    assert r["screening_class"][50, 20] == 3 and r["screening_class"][50, 0] in (1, 2)
    assert np.nanmax(r["accumulation_cells"]) <= dem.size


def test_discharge_context_requires_climatology():
    assert hyd.discharge_context({"2026-08-01": [1, 2]}, [1.0] * 100)["status"] == "abstained"
    clim = list(np.random.default_rng(0).gamma(2, 50, 365 * 12))
    r = hyd.discharge_context({"2026-08-01": [600, 700, 800], "2026-08-02": [10, 20]}, clim)
    assert r["days"][0]["member_fraction_above_p99"] == 1.0 and r["days"][1]["median_percentile_of_climate"] < 10


# ============================================================================ heatwave
def test_heat_index_and_wet_bulb_reference_values():
    assert htw.heat_index_c((90 - 32) * 5 / 9, 50) * 9 / 5 + 32 == pytest.approx(94.6, abs=0.3)     # NWS table ≈ 95 °F
    assert htw.wet_bulb_stull_c(20, 50)["value_c"] == pytest.approx(13.7, abs=0.05)              # Stull (2011) worked example


def test_imd_criteria():
    assert htw.imd_classify(46.0, None, "plains")["class"] == "heat_wave"
    assert htw.imd_classify(47.5, None, "plains")["class"] == "severe_heat_wave"
    assert htw.imd_classify(42.0, 36.5, "plains")["class"] == "heat_wave"
    assert htw.imd_classify(39.0, 30.0, "plains")["class"] == "none"
    assert htw.imd_classify(38.0, 33.0, "coastal")["class"] == "heat_wave"
    assert htw.imd_classify(42.0, None, "plains")["status"] == "insufficient_information"
    assert htw.imd_classify(42.0, 30, "desert")["status"] == "not_applicable"


def test_heatwave_events_and_imd_runs():
    hist = [(date(1995, 1, 1) + timedelta(days=i), 38.0 + RNG.normal(0, 1)) for i in range(365 * 25)]
    days = [(date(2026, 5, 1) + timedelta(days=i), t) for i, t in enumerate([38, 44, 45.5, 46, 45, 39])]
    r = htw.analyse(days, hist, "plains", forecast_from=date(2026, 5, 4))
    assert r["percentile_events"] and r["percentile_events"][0]["days"] == 4
    assert r["imd_runs"][0]["days"] >= 3 and r["days"][4]["kind"] == "forecast" and r["days"][4]["lead_days"] == 1


# ============================================================================ wildfire
def test_fwi_first_record_of_standard_test_data():
    """Inputs = first record of the standard FWI test data (Van Wagner & Pickett 1985; cffdrs ``test_fwi``):
    13 April, 17 °C, 42 %, 25 km/h, no rain, start-up codes 85/6/15, latitude > 30° N."""
    r = fir.fwi_series([{"date": "1985-04-13", "temp": 17, "rh": 42, "ws": 25, "rain": 0}], lat=40)["days"][0]
    assert r["ffmc"] == pytest.approx(87.69, abs=0.01) and r["dmc"] == pytest.approx(8.55, abs=0.01) and r["dc"] == pytest.approx(19.01, abs=0.01)
    assert r["isi"] == pytest.approx(10.85, abs=0.01) and r["bui"] == pytest.approx(8.49, abs=0.01) and r["fwi"] == pytest.approx(10.10, abs=0.01)


def test_fwi_behaviour_and_chain_breaks():
    dry = fir.ffmc(85, 30, 15, 20, 0)
    rained = fir.ffmc(85, 30, 15, 20, 20)
    assert dry > rained and fir.ffmc(85, 20, 80, 5, 20) < 85
    assert fir.isi(90, 40) > fir.isi(90, 10)
    assert fir._dmc_el(20, 6) == 10.2 and fir._dmc_el(5, 6) == 9.0 and fir._dc_fl(10, 6) == 1.4
    s = fir.fwi_series([{"date": "2026-04-01", "temp": 30, "rh": 20, "ws": 10, "rain": 0}, {"date": "2026-04-03", "temp": 30, "rh": 20, "ws": 10, "rain": 0}], 25)
    assert s["days"][1]["status"] == "chain_broken"


def test_fire_clustering_and_tracking():
    t = datetime(2026, 3, 1, 8, tzinfo=UTC)
    dets = [{"latitude": 22.0 + i * 0.002, "longitude": 80.0, "time": t, "frp": 5.0} for i in range(4)]
    dets += [{"latitude": 23.0, "longitude": 81.0, "time": t}]
    dets += [{"latitude": 22.004, "longitude": 80.006, "time": t + timedelta(hours=26), "frp": 12.0}]
    cl = fir.cluster_detections(dets)
    assert sorted(c["n_detections"] for c in cl) == [1, 1, 4]
    ev = fir.track_events(cl)
    assert len(ev) == 2 and max(e["n_clusters"] for e in ev) == 2


# ============================================================================ drought
def test_spi_standardises_and_abstains_on_short_reference():
    r = np.random.default_rng(3)
    p = r.gamma(2.0, 30.0, 12 * 45)
    p[r.uniform(size=p.size) < 0.05] = 0
    out = drt.spi(p, 1981, 1, scale=1, ref=(1981, 2020))
    v = np.array([x for x in out["values"] if x is not None])
    assert abs(v.mean()) < 0.1 and 0.9 < v.std() < 1.1
    assert drt.spi(p[:12 * 20], 1981, 1, 3)["status"] == "abstained"
    assert drt.category(-1.7) == "severe drought" and drt.drought_type(12) == "hydrological"


def test_spei_and_pet_reference():
    assert drt.extraterrestrial_radiation_mj(-20, 246) == pytest.approx(32.2, abs=0.1)   # FAO-56 Example 8
    r = np.random.default_rng(4)
    bal = r.normal(20, 40, 12 * 40)
    out = drt.spei(bal, 1981, 1, scale=3, ref=(1981, 2020))
    v = np.array([x for x in out["values"] if x is not None])
    assert out["status"] == "ok" and abs(v.mean()) < 0.15
    assert drt.condition_indices(np.ones(3), np.ones((5, 3)), ref_years=5)["status"] == "abstained"


# ============================================================================ cyclone
IBT = """SID,SEASON,NUMBER,BASIN,SUBBASIN,NAME,ISO_TIME,NATURE,LAT,LON,WMO_WIND,WMO_PRES,WMO_AGENCY,TRACK_TYPE,DIST2LAND,USA_R34_NE,USA_R34_SE,USA_R34_SW,USA_R34_NW
 ,Year, , , , , , ,degrees_north,degrees_east,kts,mb, , ,km,nmile,nmile,nmile,nmile
2099150N15088,2099,1,NI,BB,TESTSTORM,2099-05-30 00:00:00,TS,15.0,88.0,60,980,newdelhi,main,300,100,90,80,70
2099150N15088,2099,1,NI,BB,TESTSTORM,2099-05-30 06:00:00,TS,16.0,88.0,90,960,newdelhi,main,200,,,,
2099150N15088,2099,1,NI,BB,TESTSTORM,2099-05-30 12:00:00,TS,17.0,88.0,70,975,newdelhi,main,50,,,,
"""


def test_ibtracs_parse_interpolate_proximity():
    st = cyc.parse_ibtracs(IBT)["2099150N15088"]
    assert len(st["points"]) == 3 and st["peak_imd_category"] == "extremely severe cyclonic storm"
    tr = cyc.interpolate(st["points"])
    assert len(tr) == 13 and tr[3]["lat"] == pytest.approx(15.5)
    prox = cyc.asset_proximity(st, Point(88.5, 16.0), radius_km=100)
    assert 50 < prox["closest_approach_km"] < 56 and prox["closest_time"].startswith("2099-05-30T06")
    assert prox["wind_radii_check"]["quadrant"] == "NE"
    with pytest.raises(ValueError):
        cyc.official_forecast([], "", datetime(2099, 1, 1, tzinfo=UTC), "")


# ============================================================================ change detection
def test_change_methods():
    before = RNG.normal(0.5, 0.02, (64, 64))
    after = before.copy()
    after[10:20, 10:20] -= 0.3
    r = chg.index_difference(before, after, date(2025, 3, 1), date(2026, 9, 1))
    assert r["decrease"][15, 15] and not r["season"]["same_season"]
    assert "not by itself evidence of damage" in r["statement"]
    s = np.r_[RNG.normal(0, 1, 30), RNG.normal(3, 1, 30)]
    pt = chg.pettitt(s)
    assert pt["significant_5pct"] and 25 <= pt["change_index"] <= 35
    b3, a3 = np.stack([before] * 3, -1), np.stack([after] * 3, -1)
    assert chg.cva(b3, a3)["change"][15, 15]
    iso = chg.isolation_forest(np.stack([after - before, after], -1), contamination=0.03)
    assert iso["anomalous"][10:20, 10:20].mean() > 0.5


# ============================================================================ explanation
def test_explanation_abstained_and_ok():
    e = ex.explain("flood_detection", {"status": "abstained", "reason": "not bimodal"})
    assert "No result was produced" in e["sections"]["what"] and "damage, failure or loss at any asset" in e["sections"]["cannot_determine"]
    e2 = ex.explain("forecast_exposure", {"overall": "threshold_exceeded", "engine": {"id": "AETHER-EXP-H01", "version": "0.1.0"}},
                    exposure=[{"asset_name": "DC-1", "overall": "threshold_exceeded"}])
    assert "DC-1" in e2["sections"]["exposed_assets"][0] and json.dumps(e2)


def test_isd_lite_reads_noaa_nodd_and_falls_back():
    """NCEI retired direct ISD-Lite downloads (301 to AWS) in 2025: the NODD bucket is read first, NCEI only as a fallback."""
    import gzip

    import httpx
    from aether_ingest import research_datasets as rd

    line = b"2024 01 01 00   150    80 10132   270    31     4     0 -9999\n"
    seen = []

    def handler(req):
        seen.append(req.url.host)
        if req.url.host == "noaa-isd-pds.s3.amazonaws.com" and mode["s3"] == 200:
            return httpx.Response(200, content=gzip.compress(line))
        if req.url.host == "noaa-isd-pds.s3.amazonaws.com":
            return httpx.Response(mode["s3"])
        return httpx.Response(mode["ncei"], content=gzip.compress(line), headers={"location": "https://noaa-isd-pds.s3.amazonaws.com/index.html"})

    real = httpx.Client
    mp = pytest.MonkeyPatch()
    mp.setattr(rd.httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    try:
        mode = {"s3": 200, "ncei": 301}
        recs = rd.isd_lite("421810", "99999", 2024)
        assert seen == ["noaa-isd-pds.s3.amazonaws.com"] and recs[0]["air_temperature_c"] == 15.0 and recs[0]["precip_1h_mm"] == 0.0
        seen.clear()
        mode = {"s3": 404, "ncei": 200}                 # not on the mirror -> historic path
        assert len(rd.isd_lite("421810", "99999", 2024)) == 1 and seen == ["noaa-isd-pds.s3.amazonaws.com", "www.ncei.noaa.gov"]
        mode = {"s3": 404, "ncei": 404}
        assert rd.isd_lite("421810", "99999", 2024) == []
        mode = {"s3": 404, "ncei": 301}                 # year after ISD ended: absent on NODD, NCEI path retired
        assert rd.isd_lite("421810", "99999", 2026) == []
        mode = {"s3": 301, "ncei": 301}                 # only redirects -> moved again: explicit error
        with pytest.raises(httpx.HTTPStatusError):
            rd.isd_lite("421810", "99999", 2024)
        mode = {"s3": 503, "ncei": 301}                 # every mirror fails -> explicit error, never empty data
        with pytest.raises(httpx.HTTPStatusError):
            rd.isd_lite("421810", "99999", 2024)
    finally:
        mp.undo()
