#!/usr/bin/env python
"""AETHER-FLD-001 v2 — Phase 4.5 flood experiment: operational-domain training, leave-one-event-out validation and
pre-registered promotion criteria (docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_CRITERIA.md).

Domains
  grd  Sen1Floods11 S1Hand chips (Google Earth Engine S1_GRD σ°, dB) — the Phase 4 training domain.
  rtc  The SAME Sentinel-1 acquisitions re-read from Microsoft Planetary Computer ``sentinel-1-rtc`` (terrain-flattened
       γ°, linear power) onto each chip's grid — the product the operational API reads. Acquisitions are matched by
       the Sen1Floods11 metadata date (±1 day) and relative orbit; chips without a match are reported, never filled.

Stages
  reproduce   re-run the Phase 4 experiment (scripts/experiments/fld001_sen1floods11.py --mode full) — criterion C1
  fetch       RTC + Copernicus DEM (+ ESA WorldCover for failure analysis) per chip, cached on disk
  shift       GRD↔RTC backscatter differences per chip (the domain-shift evidence)
  select      algorithm × feature set chosen on VALIDATION events only (Paraguay, Sri-Lanka)
  loeo        leave-one-event-out over all 11 events for the selected candidate and the baselines
  holdout     original split (test events Bolivia, India), trained on the 7 training events
  promotion   criteria C1–C8 evaluated mechanically → promotion.json

Learned models use probability 0.5 (not tuned). Feature sets add only information available operationally:
JRC permanent water (Sen1Floods11 JRCWaterHand ≙ JRC GSW, which the API already reads) and terrain from Copernicus
DEM GLO-30. Chip-local relative elevation is NOT HAND (a 512×512 chip has no catchment context) — it is named
``elev_rel_m`` to avoid implying otherwise.

Usage: python scripts/experiments/fld001_v2.py [--domains grd rtc] [--no-reproduce] [--max-chips N]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import zlib
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "engines"), str(Path(__file__).parent)]

import _plots as plots  # noqa: E402
import fld001_sen1floods11 as v1  # noqa: E402
from aether_engines.earth_ai import datasets as ds  # noqa: E402
from aether_engines.earth_ai import flood as fld  # noqa: E402
from aether_engines.earth_ai import metrics as mt  # noqa: E402
from aether_engines.earth_ai import model_registry as mr  # noqa: E402
from aether_engines.earth_ai import s1_preprocessing as pp  # noqa: E402
from aether_engines.earth_ai.experiments import Experiment, peak_rss_mb  # noqa: E402
from aether_ingest import research_datasets as rd  # noqa: E402

SOURCE = {"grd": "s1-grd-gee-sigma0-db/1", "rtc": "s1-rtc-pc-gamma0-linear/1"}
EXTRA = {"jrc": ("jrc_permanent",), "terrain": ("elev_rel_m", "slope_deg")}
FEATURE_SETS = {"base": (), "base+jrc": EXTRA["jrc"], "base+terrain": EXTRA["terrain"], "all": EXTRA["jrc"] + EXTRA["terrain"]}
ALGOS = ("logistic", "random_forest", "hist_gradient_boosting", "gradient_boosting")
BASELINE = "splitbased_otsu_vh_lee"           # what the API runs today
THRESH = {"otsu_global_vh_lee": dict(band="VH", method="otsu", split_based=False, speckle=True),
          BASELINE: dict(band="VH", method="otsu", split_based=True, speckle=True)}
WORLDCOVER = {10: "tree cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built-up", 60: "bare/sparse", 80: "permanent water",
              90: "herbaceous wetland", 95: "mangroves", 100: "moss/lichen", 70: "snow/ice"}
VAL_EVENTS, TEST_EVENTS = ["Paraguay", "Sri-Lanka"], ["Bolivia", "India"]
PHASE4_LOGISTIC_TEST_IOU = 0.5657556996333103   # experiments/runs/20261203T033734Z_fld001_full (reproduced in 20261203T050717Z)


def make_model(kind: str, seed: int):
    from sklearn.ensemble import GradientBoostingClassifier
    if kind == "hist_gradient_boosting":
        return fld.make_classifier("gradient_boosting", seed)        # Phase 4 named HistGradientBoosting "gradient_boosting"
    if kind == "gradient_boosting":
        return GradientBoostingClassifier(n_estimators=150, max_depth=3, subsample=0.5, learning_rate=0.1, random_state=seed)
    return fld.make_classifier(kind, seed)


def feature_names(fset: str) -> tuple[str, ...]:
    return tuple(fld.FEATURES) + FEATURE_SETS[fset]


# ============================================================================ chip store
class Chips:
    """Loads one chip at a time in a given domain; RTC/DEM/WorldCover are fetched once and cached as .npy."""

    def __init__(self, data: Path, chips: list[str], events: list[str], metadata: dict | None, log=print, want_landcover: bool = True):
        self.data, self.chips, self.events, self.meta, self.log = data, chips, events, metadata, log
        self.want_landcover = want_landcover
        self.rtc_status: dict[str, str] = {}

    def grd(self, c: str):
        vv, vh, tr, crs = v1.read_s1(self.data / "S1Hand" / f"{c}_S1Hand.tif")
        lab = v1.read_label(self.data / "LabelHand" / f"{c}_LabelHand.tif")
        jp = self.data / "JRCWaterHand" / f"{c}_JRCWaterHand.tif"
        jrc = (v1.read_label(jp) == 1) if jp.exists() else np.zeros(lab.shape, bool)
        return vv, vh, lab, jrc, tr, crs

    # ---- acquisition matching
    def _event_meta(self, event: str, lon: float, lat: float) -> dict | None:
        if not self.meta:
            return None
        from shapely.geometry import Point, shape
        pt = Point(lon, lat)
        cands = []
        for f in self.meta.get("features", []):
            props = f.get("properties") or {}
            try:
                hit = f.get("geometry") and shape(f["geometry"]).buffer(0.05).contains(pt)
            except Exception:  # noqa: BLE001 — malformed geometry: fall back to name matching
                hit = False
            name_hit = any(event.lower().replace("-", " ") in str(v).lower().replace("-", " ") for v in props.values() if isinstance(v, str))
            if hit or name_hit:
                cands.append((0 if hit else 1, props))
        cands.sort(key=lambda x: x[0])
        return cands[0][1] if cands else None

    def _fetch_rtc(self, c: str, event: str, tr, shape_) -> tuple[np.ndarray, np.ndarray, dict] | None:
        h, w = shape_
        x0, y0 = tr.c, tr.f
        x1, y1 = x0 + tr.a * w, y0 + tr.e * h
        bbox = (min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        props = self._event_meta(event, (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2)
        if not props or not props.get("s1_date"):
            self.rtc_status[c] = "no Sen1Floods11 metadata match (s1_date unknown)"
            return None
        d = date.fromisoformat(str(props["s1_date"])[:10].replace("/", "-"))   # metadata writes 2018/02/15
        rel = props.get("rel_orbit_num")
        items = rd.pc_search("sentinel-1-rtc", bbox, f"{d - timedelta(days=1)}T00:00:00Z", f"{d + timedelta(days=1)}T23:59:59Z")
        if rel is not None:
            items = [i for i in items if int(i["properties"].get("sat:relative_orbit", -1)) == int(rel)]
        if not items:
            self.rtc_status[c] = f"no sentinel-1-rtc item for {d} (relative orbit {rel})"
            return None
        best = None
        for it in items:
            try:
                vv = rd.read_onto_grid(rd.pc_signed(it["assets"]["vv"]["href"], "sentinel-1-rtc"), tr, shape_, resampling="bilinear", src_nodata=-32768)
                vh = rd.read_onto_grid(rd.pc_signed(it["assets"]["vh"]["href"], "sentinel-1-rtc"), tr, shape_, resampling="bilinear", src_nodata=-32768)
            except Exception as exc:  # noqa: BLE001 — recorded per chip
                self.rtc_status[c] = f"read failed: {type(exc).__name__}: {str(exc)[:120]}"
                continue
            frac = pp.valid_fraction(vv, vh)
            if best is None or frac > best[2]["valid_fraction"]:
                best = (vv, vh, {"item": it["id"], "datetime": it["properties"].get("datetime"), "relative_orbit": it["properties"].get("sat:relative_orbit"),
                                 "valid_fraction": frac, "s1_date_metadata": d.isoformat()})
            if frac >= 0.99:
                break
        if best is None:
            return None
        if best[2]["valid_fraction"] < 0.9:
            self.rtc_status[c] = f"RTC covers only {best[2]['valid_fraction']:.0%} of the chip"
            return None
        self.rtc_status[c] = "ok"
        return best

    def rtc(self, c: str, event: str, tr, shape_):
        p = self.data / "rtc" / f"{c}.npz"
        if p.exists():
            z = np.load(p, allow_pickle=False)
            if z["vv"].size == 0:
                self.rtc_status[c] = str(z["reason"])
                return None
            self.rtc_status[c] = "ok"
            return z["vv"], z["vh"], json.loads(str(z["meta"]))
        p.parent.mkdir(parents=True, exist_ok=True)
        try:
            got = self._fetch_rtc(c, event, tr, shape_)
        except Exception as exc:  # noqa: BLE001 — network failures are recorded per chip, the run continues
            self.rtc_status[c] = f"{type(exc).__name__}: {str(exc)[:160]}"
            got = None
        if got is None:
            np.savez(p, vv=np.zeros(0), vh=np.zeros(0), meta="{}", reason=self.rtc_status.get(c, "unknown"))
            return None
        lin_vv, lin_vh, meta = got
        np.savez_compressed(p, vv=lin_vv, vh=lin_vh, meta=json.dumps(meta), reason="")
        return lin_vv, lin_vh, meta

    def aux(self, kind: str, c: str, tr, shape_) -> np.ndarray | None:
        """'dem' (Copernicus DEM GLO-30) or 'lc' (ESA WorldCover) on the chip grid; None if unavailable."""
        p = self.data / kind / f"{c}.npy"
        if p.exists():
            a = np.load(p)
            return None if a.size == 0 else a
        p.parent.mkdir(parents=True, exist_ok=True)
        coll = {"dem": "cop-dem-glo-30", "lc": "esa-worldcover"}[kind]
        h, w = shape_
        bbox = (tr.c, tr.f + tr.e * h, tr.c + tr.a * w, tr.f)
        out = None
        try:
            items = rd.pc_search(coll, bbox, "2000-01-01T00:00:00Z", "2030-12-31T23:59:59Z", limit=10)
            asset = "data" if kind == "dem" else "map"
            acc = None
            for it in items:
                if asset not in it["assets"]:
                    continue
                a = rd.read_onto_grid(rd.pc_signed(it["assets"][asset]["href"], coll), tr, shape_, resampling="bilinear" if kind == "dem" else "nearest")
                acc = a if acc is None else np.where(np.isfinite(acc), acc, a)
            out = acc
        except Exception as exc:  # noqa: BLE001
            self.log(f"{kind} unavailable for {c}: {type(exc).__name__}")
        np.save(p, out if out is not None else np.zeros(0))
        return out

    def load(self, c: str, event: str, domain: str, need_terrain: bool, need_lc: bool = False) -> dict | None:
        vv, vh, lab, jrc, tr, crs = self.grd(c)
        if domain == "rtc":
            got = self.rtc(c, event, tr, lab.shape)
            if got is None:
                return None
            vv = pp.standardise(got[0], SOURCE["rtc"])     # linear γ° → dB; no other correction (provider applied RTC)
            vh = pp.standardise(got[1], SOURCE["rtc"])
        else:
            vv, vh = pp.standardise(vv, SOURCE["grd"]), pp.standardise(vh, SOURCE["grd"])
        out = {"vv": vv, "vh": vh, "lab": lab, "jrc": jrc, "tr": tr, "area": fld.pixel_area_m2(tr, lab.shape, crs.is_geographic)}
        if need_terrain:
            dem = self.aux("dem", c, tr, lab.shape)
            out["dem"] = dem
        if need_lc and self.want_landcover:
            out["lc"] = self.aux("lc", c, tr, lab.shape)
        return out


def features(ch: dict, fset: str) -> np.ndarray | None:
    f = fld.sar_features(ch["vv"], ch["vh"])
    extra = []
    for name in FEATURE_SETS[fset]:
        if name == "jrc_permanent":
            extra.append(ch["jrc"].astype(np.float32))
        elif name in ("elev_rel_m", "slope_deg"):
            dem = ch.get("dem")
            if dem is None:
                return None
            if name == "elev_rel_m":
                extra.append((dem - np.nanpercentile(dem, 5)).astype(np.float32))
            else:
                lat = ch["tr"].f + ch["tr"].e * dem.shape[0] / 2
                dy = abs(ch["tr"].e) * 111_320.0
                dx = abs(ch["tr"].a) * 111_320.0 * np.cos(np.deg2rad(lat))
                gy, gx = np.gradient(dem, dy, dx)
                extra.append(np.degrees(np.arctan(np.hypot(gx, gy))).astype(np.float32))
    return np.concatenate([f] + [e[..., None] for e in extra], axis=-1) if extra else f


def full_features(ch: dict) -> np.ndarray:
    """All candidate features (base + jrc + terrain); terrain columns are NaN when the DEM is unavailable."""
    f = features(ch, "all")
    if f is None:
        f = features(ch, "base+jrc")
        f = np.concatenate([f, np.full(f.shape[:2] + (2,), np.nan, np.float32)], axis=-1)
    return f


# ============================================================================ scoring
def chip_counts(truth, pred, valid, area, jrc) -> dict:
    t, p = truth & valid, pred & valid
    nf = valid & ~jrc                                       # flood-only: permanent water excluded from both sides
    tp, fp, fn = int((p & t).sum()), int((p & ~t).sum()), int((~p & t & valid).sum())
    tn = int((valid & ~p & ~t).sum())
    a = area if np.ndim(area) else np.full(truth.shape, float(area))
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "ftp": int((p & t & nf).sum()), "ffp": int((p & ~t & nf).sum()), "ffn": int((~p & t & nf).sum()),
            "pred_km2": float(a[p].sum() / 1e6), "ref_km2": float(a[t].sum() / 1e6)}


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if not r.get("abstained")]
    n_all = len(rows)
    if not ok:
        return {"n_chips": 0, "abstained": n_all, "coverage": 0.0 if n_all else None}
    s = {k: sum(r[k] for r in ok) for k in ("tp", "fp", "fn", "tn", "ftp", "ffp", "ffn", "pred_km2", "ref_km2")}
    tp, fp, fn, tn = s["tp"], s["fp"], s["fn"], s["tn"]
    d = mt._div
    out = {"n_chips": len(ok), "abstained": n_all - len(ok), "coverage": len(ok) / n_all,
           "iou": d(tp, tp + fp + fn), "csi": d(tp, tp + fp + fn), "precision": d(tp, tp + fp), "recall": d(tp, tp + fn),
           "fpr": d(fp, fp + tn), "fnr": d(fn, fn + tp), "far": d(fp, fp + tp),
           "flood_only_iou": d(s["ftp"], s["ftp"] + s["ffp"] + s["ffn"]),
           "pred_km2": s["pred_km2"], "ref_km2": s["ref_km2"], "area_ratio": d(s["pred_km2"], s["ref_km2"]),
           "area_error_km2": s["pred_km2"] - s["ref_km2"]}
    p, r = out["precision"], out["recall"]
    out["f1"] = None if not p or not r else 2 * p * r / (p + r)
    return out


def by_event(rows: list[dict]) -> dict[str, dict]:
    ev = defaultdict(list)
    for r in rows:
        ev[r["event"]].append(r)
    return {e: summarise(v) for e, v in sorted(ev.items())}


def event_bootstrap_iou(rows: list[dict], seed: int = 0) -> list[float] | None:
    ev = by_event([r for r in rows if not r.get("abstained")])
    groups = [{"tp": sum(r["tp"] for r in rows if r["event"] == e and not r.get("abstained")),
               "fp": sum(r["fp"] for r in rows if r["event"] == e and not r.get("abstained")),
               "fn": sum(r["fn"] for r in rows if r["event"] == e and not r.get("abstained"))} for e in ev]
    if len(groups) < 2:
        return None
    return mt.block_bootstrap(mt.pooled_scores_by_group(groups), list(range(len(groups))), 1000, seed)["interval"]


def paired_event_diff(a_rows: list[dict], b_rows: list[dict], seed: int = 0) -> dict:
    """Per-event IoU of method A minus method B, with a 95 % bootstrap interval over events."""
    ea, eb = by_event(a_rows), by_event(b_rows)
    evs = [e for e in ea if e in eb and ea[e].get("iou") is not None and eb[e].get("iou") is not None]
    diff = np.array([ea[e]["iou"] - eb[e]["iou"] for e in evs])
    if len(diff) < 2:
        return {"events": evs, "per_event": {}, "mean": None, "ci95": None}
    b = mt.block_bootstrap(lambda idx: float(diff[idx].mean()), list(range(len(diff))), 2000, seed)
    return {"events": evs, "per_event": dict(zip(evs, diff.round(4).tolist(), strict=True)), "mean": float(diff.mean()), "ci95": b["interval"],
            "wins": int((diff >= 0).sum()), "n": len(diff), "worst_a": float(min(ea[e]["iou"] for e in evs)), "worst_b": float(min(eb[e]["iou"] for e in evs))}


def threshold_pred(ch: dict, name: str) -> np.ndarray | None:
    res = fld.detect_sar(fld.SarInput(vv_db=ch["vv"], vh_db=ch["vh"]), **THRESH[name])
    return v1.water_pred(res)


def fit_fixed_threshold(Xvh_lee: np.ndarray, y: np.ndarray) -> float:
    """Single global VH (Lee) threshold maximising pooled IoU on TRAINING pixels."""
    grid = np.arange(-32.0, -8.0, 0.25)
    best, bt = -1.0, -20.0
    for t in grid:
        p = Xvh_lee < t
        tp, fp, fn = np.sum(p & y), np.sum(p & ~y), np.sum(~p & y)
        iou = tp / max(tp + fp + fn, 1)
        if iou > best:
            best, bt = iou, float(t)
    return bt


# ============================================================================ experiment
def run(exp: Experiment, data: Path, domains: list[str], reproduce: bool, max_chips: int | None, px_per_class: int, want_landcover: bool) -> dict:
    out: dict = {"domains": domains}
    if reproduce:
        with exp.stage("reproduce"):
            rexp = Experiment(exp.dir / "reproduce", "fld001_full_reproduce", {"mode": "full", "val_events": VAL_EVENTS, "test_events": TEST_EVENTS,
                                                                            "px_per_class": 1000, "engine": fld.ENGINE}, exp.seed)
            try:
                summ = v1.full_mode(rexp, data, VAL_EVENTS, TEST_EVENTS, 1000)
                iou = summ["ml_logistic"]["test"].get("iou")
                out["reproduce"] = {"run": str(rexp.dir.relative_to(exp.dir)), "logistic_test_iou": iou, "phase4_value": PHASE4_LOGISTIC_TEST_IOU,
                                    "abs_difference": None if iou is None else abs(iou - PHASE4_LOGISTIC_TEST_IOU)}
            except Exception as exc:  # noqa: BLE001 — recorded; C1 then fails explicitly
                out["reproduce"] = {"error": f"{type(exc).__name__}: {exc}"}
            rexp.finish()
    with exp.stage("list_download"):
        layers = {L: {Path(o["name"]).name.rsplit("_", 1)[0]: o for o in rd.list_layer(L)} for L in ("S1Hand", "LabelHand", "JRCWaterHand")}
        chips = sorted(set(layers["S1Hand"]) & set(layers["LabelHand"]))
        if max_chips:
            ev0 = fld.chip_groups(chips)
            keep, seen = [], defaultdict(int)
            for c, e in zip(chips, ev0, strict=True):
                if seen[e] < max(1, max_chips // max(len(set(ev0)), 1)):
                    keep.append(c)
                    seen[e] += 1
            chips = keep
        for L in ("S1Hand", "LabelHand", "JRCWaterHand"):
            rd.download([layers[L][c] for c in chips if c in layers[L]], data / L)
        try:
            meta = rd.fetch_metadata(data)
        except Exception as exc:  # noqa: BLE001
            meta = None
            exp.log(f"metadata unavailable: {type(exc).__name__}")
    events = fld.chip_groups(chips)
    ev_of = dict(zip(chips, events, strict=True))
    split = ds.group_split(events, VAL_EVENTS, TEST_EVENTS, method="event holdout")
    exp.record("split", split.to_dict())
    exp.log(f"{len(chips)} chips, {len(set(events))} events")
    store = Chips(data, chips, events, meta, exp.log, want_landcover)
    need_terrain = True

    def run_domain(domain: str) -> dict:
        res: dict = {"source_spec": pp.SOURCES[SOURCE[domain]].to_dict()}
        # ---- fetch + domain shift
        with exp.stage(f"{domain}_load_and_sample"):
            samples = {}           # chip -> (X_all_features, y, vh_lee)
            shift = []
            avail = []
            terrain_ok = True
            for i, c in enumerate(chips):
                ch = store.load(c, ev_of[c], domain, need_terrain)
                if ch is None:
                    continue
                avail.append(c)
                if domain == "rtc":
                    g = store.grd(c)
                    m = np.isfinite(ch["vv"]) & np.isfinite(g[0]) & np.isfinite(ch["vh"]) & np.isfinite(g[1]) & (g[2] != -1)
                    if m.sum() > 100:
                        shift.append({"chip": c, "event": ev_of[c], "median_vv_rtc_minus_grd_db": float(np.median(ch["vv"][m] - g[0][m])),
                                      "median_vh_rtc_minus_grd_db": float(np.median(ch["vh"][m] - g[1][m])),
                                      "corr_vh": float(np.corrcoef(ch["vh"][m], g[1][m])[0, 1]),
                                      "rtc_item": store.rtc_status.get(c)})
                f_all = full_features(ch)
                if not np.isfinite(f_all[..., -1]).any():
                    terrain_ok = False
                valid = (ch["lab"] != -1) & np.all(np.isfinite(f_all[..., :len(fld.FEATURES) + 1]), axis=-1)
                rng = np.random.default_rng(zlib.crc32(f"{c}:{exp.seed}".encode()))   # per-chip seed: independent of chip order
                idx = ds.stratified_pixel_sample(ch["lab"], valid, px_per_class, rng)
                samples[c] = (f_all.reshape(-1, f_all.shape[-1])[idx], (ch["lab"] == 1).ravel()[idx])
                if (i + 1) % 50 == 0:
                    exp.log(f"{domain}: {i + 1}/{len(chips)} chips processed")
            res["retrieval"] = {"chips_available": len(avail), "chips_total": len(chips), "fraction": len(avail) / max(len(chips), 1),
                                "failures": {c: s for c, s in store.rtc_status.items() if s != "ok"} if domain == "rtc" else {},
                                "terrain_features_available": terrain_ok}
            if shift:
                vh = np.array([s["median_vh_rtc_minus_grd_db"] for s in shift])
                vv = np.array([s["median_vv_rtc_minus_grd_db"] for s in shift])
                res["domain_shift"] = {"n_chips": len(shift), "vh_median_db": float(np.median(vh)), "vh_iqr_db": [float(np.percentile(vh, 25)), float(np.percentile(vh, 75))],
                                       "vv_median_db": float(np.median(vv)), "vv_iqr_db": [float(np.percentile(vv, 25)), float(np.percentile(vv, 75))],
                                       "per_chip": shift}
                plots.line(list(range(len(vh))), {"VH RTC−GRD": sorted(vh.tolist()), "VV RTC−GRD": sorted(vv.tolist())}, "chip (sorted)", "median dB difference",
                           "Per-chip backscatter difference: Planetary Computer RTC γ° minus GEE GRD σ°", exp.dir / "plots" / "domain_shift_db.png")
        if not avail:
            res["status"] = "blocked: no chips available in this domain"
            return res
        fsets = [k for k in FEATURE_SETS if terrain_ok or "terrain" not in k and k != "all"]
        col = {fs: [list(feature_names("all")).index(n) for n in feature_names(fs)] for fs in fsets}
        vh_lee_col = list(fld.FEATURES).index("vh_lee_db")

        def train_set(evs: set[str], fs: str):
            X = np.concatenate([samples[c][0][:, col[fs]] for c in avail if ev_of[c] in evs])
            y = np.concatenate([samples[c][1] for c in avail if ev_of[c] in evs])
            m = np.all(np.isfinite(X), axis=1)
            return X[m], y[m]

        def evaluate(chip_list, predictors) -> dict[str, list]:
            """predictors: name -> callable(ch, fall) -> bool mask | None (abstain). One feature computation per chip."""
            rows = defaultdict(list)
            lc_rows = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
            for c in chip_list:
                ch = store.load(c, ev_of[c], domain, need_terrain, need_lc=True)
                if ch is None:
                    continue
                fall = full_features(ch)
                valid = (ch["lab"] != -1) & np.isfinite(ch["vv"]) & np.isfinite(ch["vh"])
                truth = ch["lab"] == 1
                for name, fn in predictors.items():
                    pred = fn(ch, fall, ev_of[c])
                    if pred is None:
                        rows[name].append({"chip": c, "event": ev_of[c], "abstained": True})
                        continue
                    rows[name].append({"chip": c, "event": ev_of[c], **chip_counts(truth, pred, valid, ch["area"], ch["jrc"])})
                    lc = ch.get("lc")
                    if lc is not None:
                        for code in np.unique(lc[np.isfinite(lc)]).astype(int):
                            m = valid & (lc == code)
                            cnt = lc_rows[name][int(code)]
                            cnt[0] += int((pred & truth & m).sum())
                            cnt[1] += int((pred & ~truth & m).sum())
                            cnt[2] += int((~pred & truth & m).sum())
            rows["_landcover"] = {n: {WORLDCOVER.get(k, str(k)): {"tp": v[0], "fp": v[1], "fn": v[2], "iou": mt._div(v[0], sum(v))}
                                      for k, v in d.items()} for n, d in lc_rows.items()}
            return rows

        def ml_predictor(models_by_event: dict[str, object], fs: str):
            def fn(ch, fall, ev):
                m = models_by_event[ev]
                X = fall[..., col[fs]].reshape(-1, len(col[fs]))
                ok = np.all(np.isfinite(X), axis=1)
                p = np.zeros(len(X), bool)
                if ok.any():
                    pr = m.predict_proba(X[ok])
                    p[ok] = (pr[:, 1] if np.ndim(pr) == 2 else pr) >= 0.5
                return p.reshape(fall.shape[:2])
            return fn

        def fixed_predictor(th_by_event: dict[str, float]):
            return lambda ch, fall, ev: fall[..., vh_lee_col] < th_by_event[ev]

        thr_preds = {n: (lambda n_: lambda ch, fall, ev: threshold_pred(ch, n_))(n) for n in THRESH}
        train_ev = set(split.train)

        # ---- selection on validation events (training on the 7 training events)
        with exp.stage(f"{domain}_select"):
            cands = {}
            for fs in fsets:
                X, y = train_set(train_ev, fs)
                for algo in ALGOS:
                    t0 = time.perf_counter()
                    m = make_model(algo, exp.seed).fit(X, y)
                    cands[(algo, fs)] = m
                    exp.log(f"{domain} select: trained {algo}/{fs} on {len(y)} px in {time.perf_counter() - t0:.1f}s")
            Xb, yb = train_set(train_ev, "base")
            th_train = fit_fixed_threshold(Xb[:, vh_lee_col], yb)
            val_chips = [c for c in avail if ev_of[c] in VAL_EVENTS]
            preds = {f"{a}|{fs}": ml_predictor(defaultdict(lambda m=m: m), fs) for (a, fs), m in cands.items()}
            preds.update(thr_preds)
            preds["fixed_threshold_vh_lee"] = fixed_predictor(defaultdict(lambda: th_train))
            vrows = evaluate(val_chips, preds)
            vlc = vrows.pop("_landcover")
            table = {k: summarise(v) for k, v in vrows.items()}
            elig = {k: v["iou"] for k, v in table.items() if "|" in k and v.get("iou") is not None and (v.get("coverage") or 0) >= 0.9}
            chosen = max(elig, key=elig.get)
            algo, fs = chosen.split("|")
            res["selection"] = {"criterion": "highest pooled validation IoU (Paraguay, Sri-Lanka) among learned models; probability 0.5",
                                "validation_table": table, "selected": chosen, "fixed_threshold_db_train": th_train, "landcover_validation": vlc}
            exp.log(f"{domain}: selected {chosen} (validation IoU {elig[chosen]:.3f})")

        # ---- leave-one-event-out
        with exp.stage(f"{domain}_loeo"):
            evs = sorted(set(ev_of[c] for c in avail))
            cand_m, ref_m, th = {}, {}, {}
            for e in evs:
                rest = set(evs) - {e}
                X, y = train_set(rest, fs)
                cand_m[e] = make_model(algo, exp.seed).fit(X, y)
                Xb, yb = train_set(rest, "base")
                ref_m[e] = make_model("logistic", exp.seed).fit(Xb, yb)
                th[e] = fit_fixed_threshold(Xb[:, vh_lee_col], yb)
            lrows = evaluate(avail, {"candidate": ml_predictor(cand_m, fs), "logistic_base": ml_predictor(ref_m, "base"),
                                     "fixed_threshold_vh_lee": fixed_predictor(th), **thr_preds})
            llc = lrows.pop("_landcover")
            res["loeo"] = {"methods": {k: {"pooled": summarise(v), "iou_event_bootstrap_95ci": event_bootstrap_iou(v, exp.seed), "per_event": by_event(v)}
                                       for k, v in lrows.items()},
                           "candidate_vs_baseline": paired_event_diff(lrows["candidate"], lrows[BASELINE], exp.seed),
                           "candidate_vs_logistic_base": paired_event_diff(lrows["candidate"], lrows["logistic_base"], exp.seed),
                           "fixed_thresholds_db": th, "landcover": llc}
            per_ev = res["loeo"]["methods"]
            plots.line(evs, {k: [per_ev[k]["per_event"].get(e, {}).get("iou") or 0 for e in evs] for k in ("candidate", BASELINE, "logistic_base")},
                       "held-out event", "IoU", f"Leave-one-event-out IoU ({domain.upper()} domain)", exp.dir / "plots" / f"loeo_iou_{domain}.png")

        # ---- original held-out split + artefact
        with exp.stage(f"{domain}_holdout"):
            X, y = train_set(train_ev, fs)
            final = make_model(algo, exp.seed).fit(X, y)
            Xb, yb = train_set(train_ev, "base")
            hrows = evaluate([c for c in avail if ev_of[c] in TEST_EVENTS],
                             {"candidate": ml_predictor(defaultdict(lambda: final), fs), **thr_preds,
                              "fixed_threshold_vh_lee": fixed_predictor(defaultdict(lambda: th_train))})
            hrows.pop("_landcover")
            res["holdout_test"] = {k: summarise(v) for k, v in hrows.items()}
            schema = pp.model_input_schema([SOURCE[domain]], feature_set=f"{pp.FEATURE_SET}+{fs}")
            mdir = exp.dir / "models"
            name = f"fld001_{domain}_{algo}_{fs.replace('+', '_')}"
            if algo == "logistic":
                sc, lr = final.named_steps["scale"], final.named_steps["clf"]
                art = mr.save_linear(mdir / f"{name}.json", lr.coef_, lr.intercept_, list(feature_names(fs)), "logistic", sc.mean_, sc.scale_,
                                     extra={"input_schema": schema})
            else:
                art = mr.save_skops(mdir / f"{name}.skops", final)
            op = pp.InputDescriptor(source_id=SOURCE["rtc"], bands=("VV", "VH"), pixel_spacing_m=10.0)
            res["artefact"] = {**art, "path": str(Path(art["path"]).relative_to(exp.dir)), "input_schema": schema,
                               "operational_compatibility_violations": pp.check_compatibility(schema, op)}
        # ---- compute benchmark (C7)
        with exp.stage(f"{domain}_benchmark"):
            res["benchmark"] = benchmark(final, len(col[fs]))
        return res

    for domain in domains:
        out[domain] = run_domain(domain)
    out["promotion"] = promotion(out)
    return out


def benchmark(model, n_features: int) -> dict:
    import resource
    rng = np.random.default_rng(0)
    out = {}
    for size in (512, 1024):
        vv = rng.normal(-12, 3, (size, size)).astype(np.float32)
        vh = rng.normal(-19, 3, (size, size)).astype(np.float32)
        r0 = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
        t0 = time.perf_counter()
        f = fld.sar_features(vv, vh)
        extra = np.zeros(f.shape[:2] + (n_features - f.shape[-1],), np.float32) if n_features > f.shape[-1] else None
        X = (np.concatenate([f, extra], -1) if extra is not None else f).reshape(-1, n_features)
        model.predict_proba(X)
        dt = time.perf_counter() - t0
        out[f"{size}x{size}"] = {"seconds": round(dt, 3), "peak_rss_growth_mb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024 - r0, 1)}
    return out


def promotion(o: dict) -> dict:
    """Mechanical evaluation of the pre-registered criteria for the RTC-domain candidate."""
    r = o.get("rtc") or {}
    c = {}
    rep = o.get("reproduce") or {}
    c["C1_reproduction"] = {"pass": rep.get("abs_difference") is not None and rep["abs_difference"] <= 0.01, "evidence": rep}
    ret = r.get("retrieval", {})
    c["C2_operational_domain"] = {"pass": bool(r) and ret.get("fraction", 0) >= 0.8, "evidence": {k: ret.get(k) for k in ("chips_available", "chips_total", "fraction")}}
    lo = (r.get("loeo") or {})
    d = lo.get("candidate_vs_baseline") or {}
    pc, pb = (lo.get("methods") or {}).get("candidate", {}).get("pooled", {}), (lo.get("methods") or {}).get(BASELINE, {}).get("pooled", {})
    c["C3_beats_baseline"] = {"pass": bool(d.get("ci95")) and (pc.get("iou") or 0) > (pb.get("iou") or 0) and d["ci95"][0] > 0,
                              "evidence": {"candidate_iou": pc.get("iou"), "baseline_iou": pb.get("iou"), "diff_ci95": d.get("ci95")}}
    c["C4_generalises"] = {"pass": bool(d) and d.get("wins", 0) >= 8 and d.get("worst_a", -1) >= d.get("worst_b", 2),
                           "evidence": {k: d.get(k) for k in ("wins", "n", "worst_a", "worst_b")}}
    ar = pc.get("area_ratio")
    c["C5_area_bias"] = {"pass": ar is not None and 0.75 <= ar <= 1.33, "evidence": {"area_ratio": ar}}
    ht = r.get("holdout_test") or {}
    ci, bi = (ht.get("candidate") or {}).get("iou"), (ht.get(BASELINE) or {}).get("iou")
    c["C6_holdout"] = {"pass": ci is not None and bi is not None and ci >= bi + 0.10, "evidence": {"candidate_iou": ci, "baseline_iou": bi}}
    bm = r.get("benchmark") or {}
    c["C7_compute"] = {"pass": bool(bm) and bm["512x512"]["seconds"] <= 2.0 and bm["1024x1024"]["peak_rss_growth_mb"] <= 150, "evidence": bm}
    art = r.get("artefact") or {}
    c["C8_provenance"] = {"pass": bool(art.get("sha256")) and art.get("operational_compatibility_violations") == [], "evidence": {k: art.get(k) for k in ("path", "sha256", "operational_compatibility_violations")}}
    return {"criteria": c, "all_pass": all(v["pass"] for v in c.values()), "candidate": (r.get("selection") or {}).get("selected"),
            "rule": "docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_CRITERIA.md (pre-registered)"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(ROOT / "experiments" / "runs"))
    ap.add_argument("--data", default=str(Path.home() / ".cache" / "aether" / "sen1floods11"))
    ap.add_argument("--domains", nargs="+", default=["grd", "rtc"], choices=["grd", "rtc"])
    ap.add_argument("--no-reproduce", action="store_true")
    ap.add_argument("--no-landcover", action="store_true")
    ap.add_argument("--max-chips", type=int, default=None)
    ap.add_argument("--px-per-class", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    cfg = {"domains": a.domains, "reproduce": not a.no_reproduce, "max_chips": a.max_chips, "px_per_class": a.px_per_class, "engine": fld.ENGINE,
           "preprocessing_version": pp.PREPROCESSING_VERSION, "promotion_criteria": "docs/phase4_5/PHASE_4_5_MODEL_PROMOTION_CRITERIA.md"}
    exp = Experiment(a.out, "fld001_v2", cfg, a.seed)
    try:
        res = run(exp, Path(a.data), a.domains, not a.no_reproduce, a.max_chips, a.px_per_class, not a.no_landcover)
    except Exception as exc:
        exp.record("error", f"{type(exc).__name__}: {exc}")
        exp.finish()
        print(f"FAILED: {type(exc).__name__}: {exc} ({exp.dir})")
        raise SystemExit(2) from exc
    exp.record("results", res)
    exp.record("peak_rss_mb", round(peak_rss_mb(), 1))
    out = exp.finish()
    print(json.dumps({"run": str(out), "promotion_all_pass": res["promotion"]["all_pass"], "candidate": res["promotion"]["candidate"]}, indent=1))


if __name__ == "__main__":
    main()
