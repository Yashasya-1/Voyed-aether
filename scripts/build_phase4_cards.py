#!/usr/bin/env python
"""Generate Phase 4 model cards, dataset cards and documentation figures from the registry, catalogue and committed
experiment runs (nothing typed by hand). Output: docs/phase4/model_cards/, docs/phase4/dataset_cards/, docs/phase4/figures/."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "engines"), str(ROOT / "scripts" / "experiments")]

from aether_engines.earth_ai import catalogue  # noqa: E402
from aether_engines.earth_ai import flood as FLD  # noqa: E402
from aether_engines.earth_ai import hazard_exposure as HX  # noqa: E402
from aether_engines.earth_ai.model_registry import Registry  # noqa: E402

D = ROOT / "docs" / "phase4"


def model_cards() -> None:
    out = D / "model_cards"
    out.mkdir(parents=True, exist_ok=True)
    reg = Registry(ROOT / "engines" / "aether_engines" / "earth_ai" / "models" / "registry.json")
    index = ["# Model cards (generated)", "", "| Model | Engine | Status |", "|---|---|---|"]
    for c in sorted(reg.cards.values(), key=lambda c: c.model_id):
        index.append(f"| [{c.model_id}]({c.model_id}.md) | {c.engine} | {c.status} |")
        body = [f"# Model card — {c.name}", "", f"* **Identifier / version:** `{c.model_id}` / `{c.version}`", f"* **Engine:** {c.engine}",
                f"* **Status:** **{c.status}**", f"* **Scientific objective:** {c.objective}", f"* **Algorithm:** {c.algorithm}",
                f"* **Training dataset:** {c.training_dataset or 'none (algorithmic, no trained parameters)'}", f"* **Training date:** {c.training_date or '—'}",
                f"* **Geographic validation scope:** {c.geographic_validation_scope}", f"* **Temporal validation scope:** {c.temporal_validation_scope}",
                f"* **Computational requirements:** {c.computational_requirements}",
                f"* **Artefact:** {json.dumps(c.artefact) if c.artefact else 'none bundled'}", "", "## Hyperparameters", "```json",
                json.dumps(c.hyperparameters, indent=1), "```", "", "## Validation metrics", "```json", json.dumps(c.validation_metrics, indent=1), "```", "",
                "## Known limitations", *[f"* {x}" for x in c.known_limitations], "", "## References", *[f"* {x}" for x in c.references], "",
                "## Evidence", *([f"* `{x}`" for x in c.evidence] or ["* none recorded"])]
        (out / f"{c.model_id}.md").write_text("\n".join(body) + "\n")
    (out / "README.md").write_text("\n".join(index) + "\n")


def dataset_cards() -> None:
    out = D / "dataset_cards"
    out.mkdir(parents=True, exist_ok=True)
    for d in catalogue.DATASETS:
        lines = [f"# Dataset card — {d['name']}", "", f"* **Identifier:** `{d['id']}`", f"* **Real or synthetic:** {'real' if d['real_data'] else 'SYNTHETIC (software tests only)'}",
                 f"* **Source:** {d['source']}", f"* **Licence:** {d['licence']}", f"* **Commercial use:** {d['commercial_use']}", f"* **Citation:** {d['citation']}"]
        (out / f"{d['id']}.md").write_text("\n".join(lines) + "\n")
    runs = sorted((ROOT / "experiments" / "runs").glob("*_fld001_sample"))
    if runs and (runs[-1] / "dataset_card.md").exists():
        shutil.copy(runs[-1] / "dataset_card.md", out / "sen1floods11-sample.version-card.md")


def figures() -> None:
    import _plots as P
    import rasterio
    from shapely.geometry import LineString, Point, shape
    out = D / "figures"
    out.mkdir(parents=True, exist_ok=True)
    runs = sorted((ROOT / "experiments" / "runs").glob("*_fld001_sample"))
    if runs:
        for f in (runs[-1] / "plots").glob("*.png"):
            shutil.copy(f, out / f.name)
    cache = Path.home() / ".cache" / "aether" / "sen1floods11" / "sample"
    s1p = cache / "Spain_7370579_S1Hand.tif"
    if not s1p.exists():
        return
    with rasterio.open(s1p) as r:
        s1, tr, crs = r.read().astype("float32"), r.transform, r.crs
    res = FLD.detect_sar(FLD.SarInput(vh_db=s1[1]))
    fc = FLD.polygons(np.isin(res["classes"], (1, 2, 3)), tr, str(crs), min_pixels=20)
    road, plant = LineString([(-0.785, 38.105), (-0.732, 38.105)]), Point(-0.74, 38.09)
    hz = {"hazard_type": "surface_water", "features": fc}
    e1, e2 = HX.footprint_exposure("r", "road", road, hz), HX.footprint_exposure("p", "plant", plant, hz)
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6, 5.5))
    for f in fc["features"]:
        g = shape(f["geometry"])
        for poly in getattr(g, "geoms", [g]):
            x, y = poly.exterior.xy
            ax.fill(x, y, color="#2563eb", alpha=0.55, lw=0)
    ax.plot(*road.xy, color="#dc2626", lw=2.5, label=f"hypothetical road — {e1['status']}, {e1['overlap']['overlap_fraction']:.0%} of length")
    ax.scatter([plant.x], [plant.y], color="#f59e0b", s=60, zorder=3, label=f"hypothetical facility — {e2['status']} ({e2['distance_m']:.0f} m)")
    ax.set_title("FLD-001 water (real Sentinel-1, 17 Sep 2019) × demonstration asset geometries", fontsize=8)
    ax.set_xlabel("longitude")
    ax.set_ylabel("latitude")
    ax.legend(fontsize=7, loc="lower left")
    ax.set_aspect(1 / np.cos(np.radians(38.1)))
    P.save(fig, out / "fld001_exposure_map.png")


if __name__ == "__main__":
    model_cards()
    dataset_cards()
    figures()
    print("cards and figures written")
