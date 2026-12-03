"""Offline software test of the full Sen1Floods11 experiment pipeline with SYNTHETIC chips (no network).
Proves the event-holdout pipeline, model selection on validation events and safe artefact saving work;
it says nothing about real-data skill."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.transform import from_origin

ROOT = Path(__file__).resolve().parents[2]


def _load_script():
    sys.path.insert(0, str(ROOT / "scripts" / "experiments"))
    spec = importlib.util.spec_from_file_location("fld001_exp", ROOT / "scripts" / "experiments" / "fld001_sen1floods11.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _write(path: Path, arr: np.ndarray, dtype: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", width=arr.shape[-1], height=arr.shape[-2], count=arr.shape[0] if arr.ndim == 3 else 1,
                       dtype=dtype, crs="EPSG:4326", transform=from_origin(77, 28, 0.0001, 0.0001)) as d:
        d.write(arr if arr.ndim == 3 else arr[None])


def test_full_mode_pipeline_offline(tmp_path, monkeypatch):
    mod = _load_script()
    rng = np.random.default_rng(0)
    events = ["Alpha", "Bravo", "Charlie", "Delta", "Echo"]
    objs = {"S1Hand": [], "LabelHand": [], "JRCWaterHand": []}
    data = tmp_path / "data"
    for e in events:
        for k in range(3):
            chip = f"{e}_{k}"
            truth = np.zeros((96, 96), np.int16)
            truth[20:70, 10 + 5 * k:50 + 5 * k] = 1
            truth[0:2] = -1
            vh = np.where(truth == 1, -24.0, -14.0) + rng.normal(0, 1.5, truth.shape)
            vv = vh + 7 + rng.normal(0, 1, truth.shape)
            _write(data / "S1Hand" / f"{chip}_S1Hand.tif", np.stack([vv, vh]).astype(np.float32), "float32")
            _write(data / "LabelHand" / f"{chip}_LabelHand.tif", truth, "int16")
            _write(data / "JRCWaterHand" / f"{chip}_JRCWaterHand.tif", np.zeros_like(truth), "int16")
            for L in objs:
                objs[L].append({"name": f"v1.1/data/flood_events/HandLabeled/{L}/{chip}_{L}.tif", "size": "1", "md5Hash": "x"})
    monkeypatch.setattr(mod.rd, "list_layer", lambda L: objs[L])
    monkeypatch.setattr(mod.rd, "download", lambda objects, dest: [Path(dest) / Path(o["name"]).name for o in objects])
    exp = mod.Experiment(tmp_path / "runs", "fld001_full_offline", {}, 1)
    summary = mod.full_mode(exp, data, ["Charlie"], ["Echo"], 300)
    assert summary["_selection"]["criterion"].startswith("highest pooled IoU on validation")
    assert summary["sar_splitbased_otsu_vh_lee"]["test"]["n_chips"] == 3
    assert summary["ml_logistic"]["test"]["iou"] > 0.8
    m = json.loads((exp.dir / "metrics.json").read_text())
    assert m["split"]["test"] == ["Echo"] and m["model_card"]["artefact"]["format"] in ("json", "skops")
    assert (exp.dir / "dataset_card.md").exists() and any((exp.dir / "plots").iterdir())


def test_atm001_pipeline_offline(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts" / "experiments"))
    spec = importlib.util.spec_from_file_location("atm001_exp", ROOT / "scripts" / "experiments" / "atm001_postprocessing.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    rng = np.random.default_rng(1)
    t = np.arange(np.datetime64("2024-01-01T00"), np.datetime64("2025-12-31T00"), np.timedelta64(1, "h"))
    hour = (t - t.astype("datetime64[D]")).astype(int)
    data = {}
    for i, st in enumerate(["S1", "S2", "S3"]):
        truth = 25 + i + 6 * np.sin(2 * np.pi * (hour - 9) / 24) + rng.normal(0, 1, t.size)
        obs = dict(zip(t, truth, strict=True))
        fc = {}
        for k, d in mod.LEADS.items():
            noise = rng.normal(0, 0.8 + 0.4 * d, t.size)
            fc.update({(k, ti): v + 1.5 + noise[j] for j, (ti, v) in enumerate(zip(t, truth, strict=True)) if j % 3 == 0})
        data[st] = {"station": {"icao": st}, "obs": obs, "fc": fc}
    exp = mod.Experiment(tmp_path, "atm_offline", {}, 0)
    out = mod.run(exp, data, mod.date(2024, 12, 31), mod.date(2025, 6, 30), ["S3"])
    assert set(out["by_lead"]) == set(mod.LEADS)
    assert "d1" in out["supported_leads"]["bias_corrected"]["supported"]
    assert out["by_lead"]["d1"]["test_unseen_stations"]["n"] > 0
    assert any((exp.dir / "plots").iterdir())
