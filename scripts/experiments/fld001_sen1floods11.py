#!/usr/bin/env python
"""AETHER-FLD-001 experiments on Sen1Floods11 (real Sentinel-1/-2 chips with independent hand labels).

Modes
  sample  The single official sample chip (Spain_7370579) from the authors' GitHub repository.
          Threshold and spectral-index methods are evaluated on the whole chip. Machine-learning
          baselines are trained/tested on *spatially separated blocks of the same scene* — this is
          NOT an independent test and is reported as a pipeline demonstration only.
  full    All 446 hand-labelled chips from the public GCS bucket (MD5-verified). Event-holdout split:
          whole flood events are held out for validation (model selection) and test (reported once).

Reference labels are *surface water* (permanent + flood water); the evaluation therefore measures water
detection, not flood-only detection.

Usage:  python scripts/experiments/fld001_sen1floods11.py --mode sample
        python scripts/experiments/fld001_sen1floods11.py --mode full --test-events Bolivia India --val-events Paraguay Sri-Lanka
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engines"), str(Path(__file__).parent)]

import _plots as plots  # noqa: E402
import rasterio  # noqa: E402
from aether_engines.earth_ai import datasets as ds  # noqa: E402
from aether_engines.earth_ai import flood as fld  # noqa: E402
from aether_engines.earth_ai import metrics as mt  # noqa: E402
from aether_engines.earth_ai import model_registry as mr  # noqa: E402
from aether_engines.earth_ai.experiments import Experiment, peak_rss_mb  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402

CITATION = ("Bonafilia, D., Tellman, B., Anderson, T., Issenberg, E. (2020). Sen1Floods11: a georeferenced dataset to train and test deep "
            "learning flood algorithms for Sentinel-1. CVPR Workshops, 210–211.")
THRESHOLD_METHODS = {
    "sar_otsu_vh_raw": dict(band="VH", method="otsu", split_based=False, speckle=False),
    "sar_otsu_vh_lee": dict(band="VH", method="otsu", split_based=False, speckle=True),
    "sar_ki_vh_lee": dict(band="VH", method="ki", split_based=False, speckle=True),
    "sar_otsu_vv_lee": dict(band="VV", method="otsu", split_based=False, speckle=True),
    "sar_splitbased_otsu_vh_lee": dict(band="VH", method="otsu", split_based=True, speckle=True),
}
ML_KINDS = ("logistic", "random_forest", "gradient_boosting")


MIN_COVERAGE = 0.9   # a method may become the DEFAULT only if it produces a map for >= 90 % of validation chips


def pooled_rows(rows: list[dict], role_of, role: str | None = None, event: str | None = None) -> dict:
    """Pool per-chip confusion counts. ``coverage`` = scored chips / all chips in the subset: a method that abstains
    on hard chips is scored only on easy ones, so IoU without coverage is not comparable across methods."""
    def keep(r):
        return (role is None or role_of(r["event"]) == role) and (event is None or r["event"] == event)
    sel = [r for r in rows if not r["abstained"] and keep(r)]
    n_abs = sum(1 for r in rows if r["abstained"] and keep(r))
    n_all = len(sel) + n_abs
    if not sel:
        return {"n_chips": 0, "abstained_chips": n_abs, "coverage": 0.0 if n_all else None}
    tp, fp, fn = (sum(r[k] for r in sel) for k in ("tp", "fp", "fn"))
    tn = sum(r["tn"] for r in sel)
    out = {"n_chips": len(sel), "abstained_chips": n_abs, "coverage": len(sel) / n_all, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
           "iou": mt._div(tp, tp + fp + fn), "precision": mt._div(tp, tp + fp), "recall": mt._div(tp, tp + fn), "far": mt._div(fp, tp + fp),
           "area_error_km2": float(sum(r["area_error_km2"] for r in sel)), "reference_area_km2": float(sum(r["reference_area_km2"] for r in sel))}
    p, r_ = out["precision"], out["recall"]
    out["f1"] = None if not p or not r_ else 2 * p * r_ / (p + r_)
    boot = mt.block_bootstrap(mt.pooled_scores_by_group(sel), [r["chip"] for r in sel], n_boot=500, seed=0)
    out["iou_95ci_chip_bootstrap"] = boot["interval"]
    return out


def summarise(per_chip: dict[str, list[dict]], role_of, events: list[str]) -> dict:
    summary = {name: {"validation": pooled_rows(rows, role_of, "validation"), "test": pooled_rows(rows, role_of, "test"),
                      "per_event": {ev: pooled_rows(rows, role_of, event=ev) for ev in sorted(set(events))}} for name, rows in per_chip.items()}
    summary["_selection"] = select(summary, per_chip, role_of)
    return summary


def select(summary: dict, per_chip: dict[str, list[dict]], role_of) -> dict:
    """Default method = highest pooled VALIDATION IoU among methods with validation coverage >= MIN_COVERAGE.
    Selective (abstaining) methods are reported separately, compared with the default on exactly the chips they scored."""
    methods = [k for k in summary if not k.startswith("_")]
    val = {k: summary[k]["validation"] for k in methods}
    eligible = {k: v.get("iou") or -1 for k, v in val.items() if (v.get("coverage") or 0) >= MIN_COVERAGE}
    if not eligible:
        return {"criterion": f"no method reached validation coverage >= {MIN_COVERAGE}", "selected": None}
    selected = max(eligible, key=eligible.get)
    by_chip = {k: {r["chip"]: r for r in per_chip[k]} for k in methods}
    selective = {}
    for k in methods:
        if k in eligible:
            continue
        entry = {"validation_coverage": val[k].get("coverage")}
        for role in ("validation", "test"):
            chips = [c for c, r in by_chip[k].items() if not r["abstained"] and role_of(r["event"]) == role
                     and c in by_chip[selected] and not by_chip[selected][c]["abstained"]]
            a = pooled_rows([by_chip[k][c] for c in chips], role_of)
            b = pooled_rows([by_chip[selected][c] for c in chips], role_of)
            entry[role] = {"common_chips": len(chips), "iou_selective": a.get("iou"), "iou_default_same_chips": b.get("iou"),
                           "coverage": summary[k][role].get("coverage")}
        selective[k] = entry
    return {"criterion": (f"highest pooled IoU on validation events among methods with validation coverage >= {MIN_COVERAGE:.0%} "
                          "(test events never used for selection)"),
            "min_coverage": MIN_COVERAGE, "selected": selected, "validation_iou_eligible": eligible,
            "validation_iou_all": {k: v.get("iou") for k, v in val.items()},
            "selective_methods_paired": selective}



def read_s1(p: Path) -> tuple[np.ndarray, np.ndarray, object, object]:
    with rasterio.open(p) as r:
        a = r.read().astype(np.float32)
        tr, crs = r.transform, r.crs
    a[~np.isfinite(a)] = np.nan
    return a[0], a[1], tr, crs


def read_label(p: Path) -> np.ndarray:
    with rasterio.open(p) as r:
        return r.read(1)


def water_pred(res: dict) -> np.ndarray | None:
    if res.get("status") != "ok":
        return None
    c = res["classes"]
    return np.isin(c, (fld.CLASS_FLOOD, fld.CLASS_PERMANENT, fld.CLASS_WATER_UNKNOWN))


def run_threshold(vv, vh, name):
    kw = THRESHOLD_METHODS[name]
    return fld.detect_sar(fld.SarInput(vv_db=vv, vh_db=vh), **kw)


# ============================================================================ sample mode
def sample_mode(exp: Experiment, data: Path) -> dict:
    with exp.stage("download"):
        files = rd.fetch_sample(data)
    vv, vh, tr, crs = read_s1(files["s1"])
    lab = read_label(files["label"])
    with rasterio.open(files["s2"]) as r:
        s2 = r.read().astype(np.float32) / 10000.0
    version = ds.build_version("sen1floods11-sample", "Sen1Floods11 official sample chip Spain_7370579",
                               [(files["s1"], "data", "Spain"), (files["s2"], "data", "Spain"), (files["label"], "label", "Spain")],
                               source="github.com/cloudtostreet/Sen1Floods11 (sample/)", licence="CC BY 4.0", citation=CITATION,
                               crs=str(crs), resolution="10 m (resampled grid 8.98e-5°)", variables=["S1 VV dB", "S1 VH dB", "S2 L1C B1–B12", "hand label"],
                               label_definition="-1 no data, 0 not water, 1 water (hand-labelled from Sentinel-2; includes permanent water)",
                               spatial_extent=[-0.7819, 38.0828, -0.7359, 38.1288], temporal_extent=["2019-09-17"],
                               quality_notes=["Single chip, single event (Spain, Sept 2019 DANA floods): no generalisation can be inferred.",
                                              "S2 is Level-1C top-of-atmosphere reflectance without a QA band."],
                               provenance={"retrieved_from": rd.S1F11_REPO_RAW, "sha256": rd.S1F11_SAMPLE_SHA256})
    (exp.dir / "dataset_card.md").write_text(version.card_markdown())
    exp.record("dataset", version.to_dict())
    valid = (lab != -1) & np.isfinite(vv) & np.isfinite(vh)
    truth = lab == 1
    area = fld.pixel_area_m2(tr, lab.shape, crs.is_geographic)
    ds.label_check(lab, (0, 1), -1)
    results = {}
    with exp.stage("threshold_methods"):
        for name in THRESHOLD_METHODS:
            t0 = time.perf_counter()
            res = run_threshold(vv, vh, name)
            pred = water_pred(res)
            entry = {"status": res["status"], "threshold_db": res.get("threshold_db"), "bimodality": res.get("bimodality"),
                     "split_based": {k: v for k, v in (res.get("split_based") or {}).items() if k != "bimodality"}, "runtime_s": round(time.perf_counter() - t0, 3)}
            if pred is not None:
                entry["scores"] = mt.categorical_scores(truth, pred, valid & (res["classes"] != fld.CLASS_EXCLUDED), area)
                entry["threshold_sensitivity_pixels"] = res["threshold_sensitivity_pixels"]
            else:
                entry["reason"] = res.get("reason")
            results[name] = entry
    with exp.stage("optical_indices"):
        b = {"blue": s2[1], "green": s2[2], "red": s2[3], "nir": s2[7], "swir1": s2[11], "swir2": s2[12]}
        cloud = fld.simple_cloud_screen(s2[1], s2[10])
        for idx in ("ndwi", "mndwi", "awei_nsh", "awei_sh"):
            res = fld.detect_optical(b, idx, 0.0, cloud)
            pred = res["classes"] == fld.CLASS_WATER_UNKNOWN
            results[f"optical_{idx}_toa"] = {"status": "ok", "threshold": 0.0, "cloud_screened_fraction": res["cloud_fraction"],
                                             "scores": mt.categorical_scores(truth, pred, valid & (res["classes"] != fld.CLASS_EXCLUDED), area)}
    # ---- within-scene spatial block experiment (NOT independent)
    with exp.stage("ml_block_split"):
        blocks = ds.spatial_block_split(lab.shape, block=64, fractions=(0.6, 0.2, 0.2), buffer=8, seed=exp.seed)
        feats = fld.sar_features(vv, vh)
        fvalid = valid & np.all(np.isfinite(feats), axis=-1)
        rng = np.random.default_rng(exp.seed)
        tr_idx = ds.stratified_pixel_sample(lab, fvalid & (blocks == 0), 4000, rng)
        X = feats.reshape(-1, feats.shape[-1])
        y = truth.ravel()
        test_mask = fvalid & (blocks == 2)
        block_results = {}
        for kind in ML_KINDS:
            t0 = time.perf_counter()
            clf = fld.make_classifier(kind, exp.seed).fit(X[tr_idx], y[tr_idx])
            fit_s = time.perf_counter() - t0
            t0 = time.perf_counter()
            p = clf.predict_proba(X[test_mask.ravel()])[:, 1]
            pred_s = time.perf_counter() - t0
            pred = np.zeros(y.shape, bool)
            pred[np.flatnonzero(test_mask.ravel())] = p >= 0.5
            block_results[kind] = {"scores": mt.categorical_scores(y, pred, test_mask.ravel(), np.ravel(area)),
                                   "pr_auc": mt.average_precision(y[test_mask.ravel()], p),
                                   "train_pixels": int(tr_idx.size), "fit_s": round(fit_s, 2), "predict_s": round(pred_s, 2)}
        for name in ("sar_otsu_vh_lee", "sar_splitbased_otsu_vh_lee"):
            res = run_threshold(vv, vh, name)
            pred = water_pred(res)
            if pred is not None:
                block_results[name] = {"scores": mt.categorical_scores(truth, pred, test_mask, area)}
        results["_within_scene_block_test"] = {
            "WARNING": "Train and test blocks come from the same scene (buffer 8 px). This is a pipeline demonstration, NOT an independent test.",
            "test_pixels": int(test_mask.sum()), "results": block_results}
    exp.record("results", results)
    # ---- figures
    with exp.stage("figures"):
        best = run_threshold(vv, vh, "sar_splitbased_otsu_vh_lee")
        pw = water_pred(best)
        rgb = np.clip(np.stack([s2[3], s2[2], s2[1]], -1) * 3.0, 0, 1)
        err = np.full(lab.shape, np.nan)
        if pw is not None:
            err[valid & truth & pw] = 1
            err[valid & ~truth & pw] = 2
            err[valid & truth & ~pw] = 3
        plots.panels([("Sentinel-1 VH (dB)", vh, {"cmap": "gray", "vmin": -30, "vmax": -5}), ("Sentinel-2 L1C RGB (TOA)", rgb, {}),
                      ("Hand label (water=1)", np.where(lab < 0, np.nan, lab), {"cmap": "Blues", "vmin": 0, "vmax": 1}),
                      ("FLD-001 split-based Otsu VH", np.where(pw, 1, 0) if pw is not None else np.zeros_like(lab), {"cmap": "Blues", "vmin": 0, "vmax": 1}),
                      ("1 hit · 2 false alarm · 3 miss", err, {"cmap": "brg", "vmin": 1, "vmax": 3})],
                     exp.dir / "plots" / "fld001_sample_comparison.png", "Sen1Floods11 Spain_7370579 — real Sentinel-1 vs independent hand label")
        plots.histogram(fld.lee_filter(vh), {"Otsu (Lee VH)": results["sar_otsu_vh_lee"].get("threshold_db"),
                                             "KI (Lee VH)": results["sar_ki_vh_lee"].get("threshold_db"),
                                             "split-based Otsu": results["sar_splitbased_otsu_vh_lee"].get("threshold_db")},
                        "VH backscatter after Lee filter (dB)", "Backscatter distribution by reference class", exp.dir / "plots" / "fld001_sample_histogram.png",
                        water=truth & valid)
        names = [k for k in results if not k.startswith("_") and results[k].get("scores")]
        plots.bars(names, [results[k]["scores"]["iou"] for k in names], "IoU (water class)", "Whole-chip IoU — Spain_7370579 (n = 1 chip)",
                   exp.dir / "plots" / "fld001_sample_iou.png", highlight="sar_splitbased_otsu_vh_lee")
        if results["sar_splitbased_otsu_vh_lee"].get("scores"):
            plots.confusion(results["sar_splitbased_otsu_vh_lee"]["scores"], "Split-based Otsu VH (whole chip)", exp.dir / "plots" / "fld001_sample_confusion.png")
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    return results


# ============================================================================ full mode
def full_mode(exp: Experiment, data: Path, val_events: list[str], test_events: list[str], px_per_class: int) -> dict:
    with exp.stage("list"):
        layers = {L: {Path(o["name"]).name.rsplit("_", 1)[0]: o for o in rd.list_layer(L)} for L in ("S1Hand", "LabelHand", "JRCWaterHand")}
    chips = sorted(set(layers["S1Hand"]) & set(layers["LabelHand"]))
    exp.log(f"{len(chips)} hand-labelled chips with S1 + label")
    with exp.stage("download"):
        rd.download([layers["S1Hand"][c] for c in chips], data / "S1Hand")
        rd.download([layers["LabelHand"][c] for c in chips], data / "LabelHand")
        jrc_chips = [c for c in chips if c in layers["JRCWaterHand"]]
        rd.download([layers["JRCWaterHand"][c] for c in jrc_chips], data / "JRCWaterHand")
    events = fld.chip_groups(chips)
    split = ds.group_split(events, val_events, test_events, method="event holdout")
    version = ds.build_version("sen1floods11-handlabeled", "Sen1Floods11 v1.1 hand-labelled chips (S1Hand, LabelHand)",
                               [(data / "S1Hand" / f"{c}_S1Hand.tif", "data", e) for c, e in zip(chips, events, strict=True)]
                               + [(data / "LabelHand" / f"{c}_LabelHand.tif", "label", e) for c, e in zip(chips, events, strict=True)],
                               source="gs://sen1floods11/v1.1 (public HTTPS, MD5 verified)", licence="CC BY 4.0", citation=CITATION, crs="EPSG:4326",
                               resolution="10 m", variables=["VV dB", "VH dB", "label"], label_definition="-1 no data, 0 not water, 1 water",
                               quality_notes=["Labels from Sentinel-2 interpretation; the S1/S2 acquisitions are up to a few days apart.",
                                              "Event holdout split; chips of one event never appear in two splits."],
                               provenance={"split": split.to_dict()})
    (exp.dir / "dataset_card.md").write_text(version.card_markdown())
    exp.record("dataset", {k: v for k, v in version.to_dict().items() if k != "files"})
    exp.record("split", split.to_dict())
    rng = np.random.default_rng(exp.seed)

    def load(c):
        vv, vh, tr, crs = read_s1(data / "S1Hand" / f"{c}_S1Hand.tif")
        lab = read_label(data / "LabelHand" / f"{c}_LabelHand.tif")
        return vv, vh, lab, fld.pixel_area_m2(tr, lab.shape, crs.is_geographic)

    # ---- threshold methods: no training; evaluated on every chip, aggregated per event
    per_chip: dict[str, list] = defaultdict(list)
    Xtr, ytr = [], []
    with exp.stage("threshold_methods_and_sampling"):
        for c, e in zip(chips, events, strict=True):
            vv, vh, lab, area = load(c)
            valid = (lab != -1) & np.isfinite(vv) & np.isfinite(vh)
            truth = lab == 1
            for name in THRESHOLD_METHODS:
                res = run_threshold(vv, vh, name)
                pred = water_pred(res)
                if pred is None:   # abstention counts against coverage, and is reported
                    per_chip[name].append({"chip": c, "event": e, "abstained": True, "reason": res.get("reason")})
                    continue
                s = mt.categorical_scores(truth, pred, valid & (res["classes"] != fld.CLASS_EXCLUDED), area)
                per_chip[name].append({"chip": c, "event": e, "abstained": False, **{k: s[k] for k in ("tp", "fp", "fn", "tn", "area_error_km2", "reference_area_km2")}})
            if split.role_of(e) == "train":
                f = fld.sar_features(vv, vh)
                fv = valid & np.all(np.isfinite(f), axis=-1)
                idx = ds.stratified_pixel_sample(lab, fv, px_per_class, rng)
                Xtr.append(f.reshape(-1, f.shape[-1])[idx])
                ytr.append(truth.ravel()[idx])
    Xtr, ytr = np.concatenate(Xtr), np.concatenate(ytr)
    exp.record("training_pixels", int(ytr.size))

    # ---- ML training
    models = {}
    with exp.stage("ml_training"):
        for kind in ML_KINDS:
            t0 = time.perf_counter()
            models[kind] = fld.make_classifier(kind, exp.seed).fit(Xtr, ytr)
            exp.log(f"trained {kind} in {time.perf_counter() - t0:.1f}s")
    with exp.stage("ml_inference"):
        for c, e in zip(chips, events, strict=True):
            if split.role_of(e) == "train":
                continue
            vv, vh, lab, area = load(c)
            f = fld.sar_features(vv, vh)
            fv = (lab != -1) & np.all(np.isfinite(f), axis=-1)
            X = f.reshape(-1, f.shape[-1])[fv.ravel()]
            y = (lab == 1).ravel()[fv.ravel()]
            a = np.ravel(area)[fv.ravel()] if np.ndim(area) else area
            for kind, m in models.items():
                p = m.predict_proba(X)[:, 1] if len(X) else np.array([])
                s = mt.categorical_scores(y, p >= 0.5, None, a) if len(X) else None
                if s is None:
                    per_chip[f"ml_{kind}"].append({"chip": c, "event": e, "abstained": True, "reason": "no valid pixels"})
                else:
                    per_chip[f"ml_{kind}"].append({"chip": c, "event": e, "abstained": False, **{k: s[k] for k in ("tp", "fp", "fn", "tn", "area_error_km2", "reference_area_km2")}})
    summary = summarise(per_chip, split.role_of, events)
    exp.record("summary", summary)
    # ---- save the best ML model as a safe artefact + card
    best_ml = max((k for k in summary if k.startswith("ml_")), key=lambda k: summary[k]["validation"].get("iou") or -1)  # ML methods never abstain
    kind = best_ml.removeprefix("ml_")
    model = models[kind]
    if kind == "logistic":
        sc, lr = model.named_steps["scale"], model.named_steps["clf"]
        art = mr.save_linear(exp.dir / "models" / "fld001_logistic.json", lr.coef_, lr.intercept_, list(fld.FEATURES), "logistic", sc.mean_, sc.scale_)
    else:
        art = mr.save_skops(exp.dir / "models" / f"fld001_{kind}.skops", model)
    card = mr.ModelCard(model_id=f"fld001-sar-{kind.replace('_', '-')}", name=f"FLD-001 SAR water classifier ({kind})", version="0.1.0", engine="AETHER-FLD-001",
                        objective="Per-pixel open-water classification from Sentinel-1 VV/VH backscatter", algorithm=kind, status="scientifically_evaluated",
                        feature_definitions={f: f for f in fld.FEATURES}, hyperparameters=model.get_params() if kind != "logistic" else {"C": 1.0},
                        training_dataset=f"sen1floods11-handlabeled@{version.version}", training_date=time.strftime("%Y-%m-%d"),
                        validation_metrics={"validation": summary[best_ml]["validation"], "test": summary[best_ml]["test"]},
                        geographic_validation_scope=f"Sen1Floods11 test events {test_events} (event holdout)", temporal_validation_scope="2016–2019 flood events",
                        computational_requirements="CPU; ~seconds per 512×512 chip", artefact=art, references=[CITATION],
                        known_limitations=["Labels include permanent water; flood-only skill not measured.", "11 events; generalisation to other regions unknown."])
    exp.record("model_card", card.to_dict())
    with exp.stage("figures"):
        full_figures(summary, best_ml, test_events, sorted(set(events)), exp.dir / "plots")
    exp.record("per_chip", {k: v for k, v in per_chip.items()})
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    return summary


def full_figures(summary: dict, best_ml: str, test_events: list[str], events: list[str], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    selected = summary["_selection"]["selected"]
    names = [k for k in summary if not k.startswith("_")]
    label = {k: f"{k} (cov {summary[k]['test'].get('coverage') or 0:.0%})" for k in names}
    plots.bars([label[k] for k in names], [summary[k]["test"].get("iou") for k in names],
               "pooled IoU on scored test chips", f"Test events {test_events}; cov = share of chips scored",
               out / "fld001_full_test_iou.png", highlight=label.get(selected))
    for k in dict.fromkeys((selected, "sar_otsu_vh_raw", "sar_splitbased_otsu_vh_lee")):
        if k and summary.get(k, {}).get("test", {}).get("tp") is not None:
            plots.confusion(summary[k]["test"], f"{k} — test events", out / f"fld001_full_confusion_{k}.png")
    fig_series = {k: [summary[k]["per_event"][ev].get("iou") or 0 for ev in events] for k in ("sar_splitbased_otsu_vh_lee", "sar_otsu_vh_lee", best_ml)}
    plots.line(events, fig_series, "event", "IoU", "Per-event IoU (all events; train events optimistic for ML)", out / "fld001_full_per_event_iou.png")


def resummarise(run_dir: Path) -> dict:
    """Recompute pooled metrics and the (coverage-aware) selection from a finished full run's stored per-chip counts.
    Needs no data download. The original metrics.json is left untouched; results go to reanalysis.json."""
    m = json.loads((run_dir / "metrics.json").read_text())
    sp = m["split"]
    role = {**{e: "train" for e in sp["train"]}, **{e: "validation" for e in sp["validation"]}, **{e: "test" for e in sp["test"]}}
    per_chip = m["per_chip"]
    events = sorted({r["event"] for rows in per_chip.values() for r in rows})
    summary = summarise(per_chip, role.get, events)
    best_ml = max((k for k in summary if k.startswith("ml_")), key=lambda k: summary[k]["validation"].get("iou") or -1)
    full_figures(summary, best_ml, sp["test"], events, run_dir / "plots" / "reanalysis")
    out = {"source_run": run_dir.name, "reason": ("Selection rule corrected to require >= 90 % validation coverage: the original rule compared "
                                                  "pooled IoU of abstaining methods (scored only on bimodal, easier chips) with methods scored on all chips."),
           "original_selection": (m.get("summary", {}).get("_selection") or {}).get("selected"), "summary": summary,
           "finished_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    (run_dir / "reanalysis.json").write_text(json.dumps(out, indent=1, default=float))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("sample", "full"), default="sample")
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--data", default=str(Path.home() / ".cache" / "aether" / "sen1floods11"))
    ap.add_argument("--val-events", nargs="*", default=["Paraguay", "Sri-Lanka"])
    ap.add_argument("--test-events", nargs="*", default=["Bolivia", "India"])
    ap.add_argument("--px-per-class", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--resummarise", metavar="RUN_DIR", help="recompute metrics/selection of a finished full run from stored per-chip counts")
    a = ap.parse_args()
    if a.resummarise:
        r = resummarise(Path(a.resummarise))
        print(json.dumps({"run": a.resummarise, "selected": r["summary"]["_selection"]["selected"], "original_selection": r["original_selection"]}))
        return
    cfg = {"mode": a.mode, "val_events": a.val_events, "test_events": a.test_events, "px_per_class": a.px_per_class, "engine": fld.ENGINE}
    exp = Experiment(a.out, f"fld001_{a.mode}", cfg, a.seed)
    try:
        res = sample_mode(exp, Path(a.data) / "sample") if a.mode == "sample" else full_mode(exp, Path(a.data), a.val_events, a.test_events, a.px_per_class)
    except Exception as exc:
        exp.record("error", f"{type(exc).__name__}: {exc}")
        exp.finish()
        print(f"FAILED: {type(exc).__name__}: {exc}  ({exp.dir})")
        raise SystemExit(2) from exc
    out = exp.finish()
    print(json.dumps({"run": str(out), "keys": list(res)[:12]}, indent=1))


if __name__ == "__main__":
    main()
