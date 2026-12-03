#!/usr/bin/env python
"""Generate the Phase 4 model registry (JSON) and database seed from aether_engines.earth_ai.catalogue plus
committed experiment runs (experiments/runs/*). Real-data evaluation numbers are copied from the run's
metrics.json — never typed by hand.

Writes:
  engines/aether_engines/earth_ai/models/registry.json
  database/seeds/0004_phase4_model_catalogue.sql
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "engines"))

from aether_engines.earth_ai import catalogue  # noqa: E402
from aether_engines.earth_ai import s1_preprocessing as s1pp  # noqa: E402
from aether_engines.earth_ai.model_registry import Registry  # noqa: E402

RUNS = ROOT / "experiments" / "runs"


def q(s) -> str:
    return "null" if s is None else "'" + str(s).replace("'", "''") + "'"


def arr(xs) -> str:
    return "array[" + ",".join(q(x) for x in xs) + "]::text[]" if xs else "'{}'::text[]"


def j(o) -> str:
    return q(json.dumps(o, default=str, sort_keys=True)) + "::jsonb"


def latest(pattern: str) -> Path | None:
    c = sorted(RUNS.glob(pattern))
    return c[-1] if c else None


FULL_METHODS = {"sar_splitbased_otsu_vh_lee": "fld001-sar-splitbased-otsu-vh", "sar_otsu_vh_lee": "fld001-sar-otsu-vh-lee",
                "sar_ki_vh_lee": "fld001-sar-ki-vh-lee", "ml_logistic": "fld001-sar-logistic", "ml_random_forest": "fld001-sar-random-forest",
                "ml_gradient_boosting": "fld001-sar-gradient-boosting"}


def full_summary(run: Path) -> dict:
    """Pooled metrics of a full run; the coverage-aware re-analysis (reanalysis.json) supersedes the original summary when present."""
    ra = run / "reanalysis.json"
    if ra.exists():
        return json.loads(ra.read_text())["summary"]
    return json.loads((run / "metrics.json").read_text())["summary"]


def full_evaluations() -> tuple[dict | None, dict | None, list[tuple]]:
    run = latest("*_fld001_full")
    if not run:
        return None, None, []
    m = json.loads((run / "metrics.json").read_text())
    if "error" in m or "summary" not in m:
        return None, None, []
    cfg = json.loads((run / "config.json").read_text())
    summ = full_summary(run)
    exp = {"name": run.name, "engine": "AETHER-FLD-001", "seed": cfg.get("seed"), "config": cfg,
           "hardware": json.loads((run / "hardware.json").read_text()),
           "resources": json.loads((run / "resources.json").read_text()) if (run / "resources.json").exists() else {},
           "run_path": f"experiments/runs/{run.name}", "started_at": cfg.get("started_at"), "finished_at": m.get("_finished_at"),
           "summary": {"selection": summ["_selection"].get("selected"), "criterion": summ["_selection"].get("criterion"),
                       "test": {k: {"iou": v["test"].get("iou"), "coverage": v["test"].get("coverage")} for k, v in summ.items() if not k.startswith("_")},
                       "reanalysis": (run / "reanalysis.json").exists()}}
    rows = []
    for key, mid in FULL_METHODS.items():
        for split in ("validation", "test"):
            sc = summ.get(key, {}).get(split) or {}
            if not sc.get("n_chips"):
                continue
            n_px = sum(sc[k] for k in ("tp", "fp", "fn", "tn"))
            scope = f"Sen1Floods11 {split} events {m['split'][split]} ({sc['n_chips']} chips scored, {sc['abstained_chips']} abstained)"
            for metric in ("iou", "f1", "precision", "recall", "far", "coverage"):
                if sc.get(metric) is not None:
                    ci = sc.get("iou_95ci_chip_bootstrap") if metric == "iou" else None
                    rows.append((mid, metric, sc[metric], n_px, split, scope, ci))
    return exp, m["dataset"], rows


def sample_evaluations() -> tuple[dict | None, list[tuple]]:
    run = latest("*_fld001_sample")
    if not run:
        return None, []
    m = json.loads((run / "metrics.json").read_text())
    cfg = json.loads((run / "config.json").read_text())
    hw = json.loads((run / "hardware.json").read_text())
    res = json.loads((run / "resources.json").read_text()) if (run / "resources.json").exists() else {}
    exp = {"name": run.name, "engine": "AETHER-FLD-001", "status": "completed", "real_data": True, "seed": cfg.get("seed"), "config": cfg,
           "hardware": hw, "resources": res, "run_path": f"experiments/runs/{run.name}", "started_at": cfg.get("started_at"),
           "summary": {k: (v.get("scores") or {}).get("iou") for k, v in m["results"].items() if not k.startswith("_")}}
    mapping = {"sar_splitbased_otsu_vh_lee": "fld001-sar-splitbased-otsu-vh", "sar_otsu_vh_lee": "fld001-sar-otsu-vh-lee",
               "sar_ki_vh_lee": "fld001-sar-ki-vh-lee", "optical_awei_nsh_toa": "fld001-optical-awei-nsh", "optical_mndwi_toa": "fld001-optical-mndwi"}
    rows = []
    for key, mid in mapping.items():
        s = m["results"].get(key, {}).get("scores")
        if not s:
            continue
        for metric in ("iou", "f1", "precision", "recall", "far"):
            if s.get(metric) is not None:
                rows.append((mid, metric, s[metric], s["n"], "all", "Sen1Floods11 Spain_7370579 (1 chip, 1 event)"))
    return exp, rows


def full_run_cards() -> dict[str, dict]:
    """Model cards from successful real-data experiment runs (failed/blocked runs carry an 'error' key and are ignored)."""
    out: dict[str, dict] = {}
    run = latest("*_fld001_full")
    if run:
        m = json.loads((run / "metrics.json").read_text())
        if "error" not in m and m.get("model_card"):
            card = m["model_card"]
            art = card.get("artefact")
            if art:
                src = run / "models" / Path(art["path"]).name   # stored path may be the CI runner's absolute path
                dst = ROOT / "engines" / "aether_engines" / "earth_ai" / "models" / "artefacts" / src.name
                dst.parent.mkdir(parents=True, exist_ok=True)
                if src.exists():
                    dst.write_bytes(src.read_bytes())
                card["artefact"] = {**art, "path": str(dst.relative_to(ROOT))}
            card["evidence"] = [f"experiments/runs/{run.name}"]
            summ = full_summary(run)
            ml = "ml_" + card["model_id"].removeprefix("fld001-sar-").replace("-", "_")
            if ml in summ:
                card["validation_metrics"] = {"event_holdout_test": summ[ml]["test"], "event_holdout_validation": summ[ml]["validation"],
                                              "selection": {k: summ["_selection"].get(k) for k in ("criterion", "selected")}}
            out[card["model_id"]] = card
    run = latest("*_atm001_postprocessing")
    if run:
        m = json.loads((run / "metrics.json").read_text())
        if "error" not in m and m.get("results"):
            sup = m["results"]["supported_leads"]
            out["atm001-mos-t2m"] = {"status": "scientifically_evaluated",
                                     "validation_metrics": {"supported_leads": {k: v["supported"] for k, v in sup.items()}},
                                     "geographic_validation_scope": "Indian ISD stations in the run config (unseen-station test included)",
                                     "temporal_validation_scope": "test period after the validation period (time-ordered, 3-day embargo)",
                                     "evidence": [f"experiments/runs/{run.name}"]}
    return out


def main():
    reg = Registry(ROOT / "engines" / "aether_engines" / "earth_ai" / "models" / "registry.json")
    reg.cards.clear()
    exp, evals = sample_evaluations()
    fexp_ok, fds_ok, _ = full_evaluations()
    fsplit = fds_ok["provenance"]["split"] if fds_ok else {}
    for c in catalogue.MODELS:
        c = type(c)(**c.to_dict())
        ev = [e for e in evals if e[0] == c.model_id]
        if ev and exp:
            c.validation_metrics = {"sen1floods11_sample_chip": {e[1]: e[2] for e in ev}, "note": "n = 1 real chip; not a generalisation estimate"}
            c.evidence.append(exp["run_path"])
        if c.model_id in FULL_METHODS.values() and fexp_ok:
            key = next(k for k, v in FULL_METHODS.items() if v == c.model_id)
            summ = full_summary(ROOT / fexp_ok["run_path"])
            c.validation_metrics = {"event_holdout_test": summ[key]["test"], "event_holdout_validation": summ[key]["validation"],
                                    **({"sen1floods11_sample_chip": c.validation_metrics["sen1floods11_sample_chip"]} if "sen1floods11_sample_chip" in c.validation_metrics else {}),
                                    "note": "event holdout: whole events held out; IoU pooled over scored chips (see coverage)"}
            c.geographic_validation_scope = f"Sen1Floods11 event holdout — validation {fsplit['validation']}, test {fsplit['test']} (446 GRD chips, 11 events)"
            c.temporal_validation_scope = "2016–2019 flood events"
            c.evidence.append(fexp_ok["run_path"])
        if c.model_id in ("fld001-sar-logistic", "fld001-sar-random-forest", "fld001-sar-gradient-boosting"):
            # trained on Sen1Floods11 GRD σ° chips: the declared schema is what keeps them off operational RTC input
            c.input_schema = s1pp.model_input_schema(["s1-grd-gee-sigma0-db/1"])
        upd = full_run_cards().get(c.model_id)
        if upd:
            for k in ("status", "validation_metrics", "geographic_validation_scope", "temporal_validation_scope", "artefact", "training_dataset",
                      "training_date", "hyperparameters"):
                if upd.get(k) is not None:
                    setattr(c, k, upd[k] if k != "hyperparameters" else {kk: v for kk, v in upd[k].items() if isinstance(v, (int, float, str, bool, type(None)))})
            c.evidence = list(dict.fromkeys(c.evidence + upd.get("evidence", [])))
        reg.register(c)
    reg.save()
    out = ["-- GENERATED by scripts/build_phase4_catalogue.py — do not edit by hand.", "-- Phase 4 model and dataset catalogue (idempotent).", ""]
    for c in catalogue.MODELS:
        out.append(f"insert into public.scientific_models (id, name, engine, description, methodology, status, references_, objective, algorithm, phase) values "
                   f"({q(c.model_id)}, {q(c.name)}, {q(c.engine)}, {q(c.objective)}, {q(c.algorithm)}, 'experimental', {arr(c.references)}, {q(c.objective)}, {q(c.algorithm)}, 4) "
                   "on conflict (id) do update set name = excluded.name, description = excluded.description, methodology = excluded.methodology, "
                   "references_ = excluded.references_, objective = excluded.objective, algorithm = excluded.algorithm, phase = 4;")
        card = reg.cards[c.key]
        out.append(f"insert into public.model_versions (model_id, version, configuration, status, hyperparameters, validation_metrics, "
                   f"geographic_validation_scope, temporal_validation_scope, computational_requirements, known_limitations, evidence, input_schema) values "
                   f"({q(c.model_id)}, {q(c.version)}, '{{}}'::jsonb, {q(card.status)}, {j(card.hyperparameters)}, {j(card.validation_metrics)}, "
                   f"{q(card.geographic_validation_scope)}, {q(card.temporal_validation_scope)}, {q(c.computational_requirements)}, {arr(c.known_limitations)}, {arr(card.evidence)}, {j(card.input_schema)}) "
                   "on conflict (model_id, version) do update set status = excluded.status, hyperparameters = excluded.hyperparameters, "
                   "validation_metrics = excluded.validation_metrics, known_limitations = excluded.known_limitations, evidence = excluded.evidence, "
                   "geographic_validation_scope = excluded.geographic_validation_scope, temporal_validation_scope = excluded.temporal_validation_scope, "
                   "computational_requirements = excluded.computational_requirements, input_schema = excluded.input_schema, updated_at = now();")
    out.append("")
    for d in catalogue.DATASETS:
        out.append(f"insert into public.training_datasets (id, name, source, licence, citation, commercial_use, real_data) values "
                   f"({q(d['id'])}, {q(d['name'])}, {q(d['source'])}, {q(d['licence'])}, {q(d['citation'])}, {q(d['commercial_use'])}, {str(d['real_data']).lower()}) "
                   "on conflict (id) do update set name = excluded.name, source = excluded.source, licence = excluded.licence, citation = excluded.citation, "
                   "commercial_use = excluded.commercial_use, real_data = excluded.real_data;")
    if exp:
        ds = json.loads((RUNS / exp["name"] / "metrics.json").read_text())["dataset"]
        out.append("")
        out.append(f"insert into public.dataset_versions (dataset_id, version, manifest, n_files, total_bytes, spatial_extent, temporal_start, temporal_end, "
                   f"label_definition, quality_notes, card) values ('sen1floods11-sample', {q(ds['version'])}, {j(ds['files'])}, {ds['n_files']}, {ds['total_bytes']}, "
                   f"extensions.st_geogfromtext('SRID=4326;POLYGON((-0.7819 38.0828,-0.7359 38.0828,-0.7359 38.1288,-0.7819 38.1288,-0.7819 38.0828))'), "
                   f"'2019-09-17', '2019-09-17', {q(ds['label_definition'])}, {arr(ds['quality_notes'])}, "
                   f"{q((RUNS / exp['name'] / 'dataset_card.md').read_text())}) on conflict (dataset_id, version) do nothing;")
        out.append(f"insert into public.scientific_experiments (id, name, engine, status, real_data, seed, config, hardware, resources, summary, run_path, started_at, finished_at) "
                   f"select extensions.gen_random_uuid(), {q(exp['name'])}, {q(exp['engine'])}, 'completed', true, {exp['seed']}, {j(exp['config'])}, {j(exp['hardware'])}, "
                   f"{j(exp['resources'])}, {j(exp['summary'])}, {q(exp['run_path'])}, {q(exp['started_at'])}, {q(exp['started_at'])} "
                   f"where not exists (select 1 from public.scientific_experiments where name = {q(exp['name'])});")
        for mid, metric, value, n, split, scope in evals:
            out.append(f"insert into public.model_evaluations (model_version_id, experiment_id, dataset_version_id, metric, value, split, geographic_scope, "
                       f"temporal_scope, real_data, n_samples, notes) select v.id, e.id, d.id, {q(metric)}, {value}, {q(split)}, {q(scope)}, '2019-09', true, {n}, "
                       f"'Whole-chip evaluation against independent hand labels; single chip — no generalisation claim' "
                       f"from public.model_versions v, public.scientific_experiments e, public.dataset_versions d "
                       f"where v.model_id = {q(mid)} and v.version = '0.1.0' and e.name = {q(exp['name'])} and d.dataset_id = 'sen1floods11-sample' "
                       f"and not exists (select 1 from public.model_evaluations x where x.model_version_id = v.id and x.experiment_id = e.id and x.metric = {q(metric)});")
    fexp, fds, frows = full_evaluations()
    if fexp:
        out.append("")
        out.append(f"insert into public.dataset_versions (dataset_id, version, manifest, n_files, total_bytes, label_definition, quality_notes, split) values "
                   f"('sen1floods11-handlabeled', {q(fds['version'])}, {j(fds.get('provenance') or {})}, {fds['n_files']}, {fds['total_bytes']}, "
                   f"{q(fds['label_definition'])}, {arr(fds['quality_notes'])}, {j(fds['provenance'].get('split') or {})}) on conflict (dataset_id, version) do nothing;")
        out.append(f"insert into public.scientific_experiments (id, name, engine, status, real_data, seed, config, hardware, resources, summary, run_path, started_at, finished_at) "
                   f"select extensions.gen_random_uuid(), {q(fexp['name'])}, {q(fexp['engine'])}, 'completed', true, {fexp['seed']}, {j(fexp['config'])}, {j(fexp['hardware'])}, "
                   f"{j(fexp['resources'])}, {j(fexp['summary'])}, {q(fexp['run_path'])}, {q(fexp['started_at'])}, {q(fexp['finished_at'])} "
                   f"where not exists (select 1 from public.scientific_experiments where name = {q(fexp['name'])});")
        for mid, metric, value, n, split, scope, ci in frows:
            civ = "null" if not ci else f"array[{float(ci[0])}, {float(ci[1])}]::double precision[]"
            out.append(f"insert into public.model_evaluations (model_version_id, experiment_id, dataset_version_id, metric, value, split, geographic_scope, "
                       f"temporal_scope, real_data, n_samples, interval_95, notes) select v.id, e.id, d.id, {q(metric)}, {value}, {q(split)}, {q(scope)}, '2016–2019 flood events', true, {n}, {civ}, "
                       f"'Event-holdout evaluation (whole events held out); pooled over scored chips; n_samples = labelled pixels; interval = chip bootstrap' "
                       f"from public.model_versions v, public.scientific_experiments e, public.dataset_versions d "
                       f"where v.model_id = {q(mid)} and v.version = '0.1.0' and e.name = {q(fexp['name'])} and d.dataset_id = 'sen1floods11-handlabeled' and d.version = {q(fds['version'])} "
                       f"and not exists (select 1 from public.model_evaluations x where x.model_version_id = v.id and x.experiment_id = e.id and x.metric = {q(metric)} and x.split = {q(split)});")
    (ROOT / "database" / "seeds" / "0004_phase4_model_catalogue.sql").write_text("\n".join(out) + "\n")
    print(f"registry: {len(reg.cards)} models; seed: {len(out)} lines; evaluations: {len(evals)} sample + {len(frows)} event-holdout")


if __name__ == "__main__":
    main()
