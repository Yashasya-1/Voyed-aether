"""Matplotlib helpers for experiment figures (Agg backend; no display)."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def save(fig, path: str | Path) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=110, bbox_inches="tight")
    plt.close(fig)
    return str(path)


def confusion(counts: dict, title: str, path: str | Path) -> str:
    m = np.array([[counts["tn"], counts["fp"]], [counts["fn"], counts["tp"]]], float)
    fig, ax = plt.subplots(figsize=(3.6, 3.2))
    ax.imshow(m, cmap="Blues")
    for (i, j), v in np.ndenumerate(m):
        ax.text(j, i, f"{int(v):,}", ha="center", va="center", color="black" if v < m.max() * 0.6 else "white", fontsize=9)
    ax.set_xticks([0, 1], ["pred: not water", "pred: water"], fontsize=8)
    ax.set_yticks([0, 1], ["ref: not water", "ref: water"], fontsize=8)
    ax.set_title(title, fontsize=9)
    return save(fig, path)


def bars(names: list[str], values: list[float | None], ylabel: str, title: str, path: str | Path, highlight: str | None = None) -> str:
    fig, ax = plt.subplots(figsize=(max(5, 0.6 * len(names) + 2), 3.4))
    vals = [0 if v is None else v for v in values]
    colors = ["#c2410c" if n == highlight else "#2563eb" for n in names]
    ax.bar(range(len(names)), vals, color=colors)
    for i, v in enumerate(values):
        ax.text(i, (v or 0) + 0.01, "n/a" if v is None else f"{v:.3f}", ha="center", fontsize=7)
    ax.set_xticks(range(len(names)), names, rotation=35, ha="right", fontsize=8)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.05)
    ax.set_title(title, fontsize=9)
    ax.grid(axis="y", alpha=0.3)
    return save(fig, path)


def panels(images: list[tuple[str, np.ndarray, dict]], path: str | Path, suptitle: str = "") -> str:
    fig, axes = plt.subplots(1, len(images), figsize=(3.2 * len(images), 3.4))
    for ax, (title, img, kw) in zip(np.atleast_1d(axes), images, strict=False):
        im = ax.imshow(img, **kw)
        ax.set_title(title, fontsize=8)
        ax.set_xticks([])
        ax.set_yticks([])
        if kw.get("cmap") not in (None,) and img.ndim == 2 and kw.get("colorbar", True) is not False:
            fig.colorbar(im, ax=ax, fraction=0.046, pad=0.02)
    if suptitle:
        fig.suptitle(suptitle, fontsize=9)
    return save(fig, path)


def histogram(values: np.ndarray, thresholds: dict[str, float | None], xlabel: str, title: str, path: str | Path,
              water: np.ndarray | None = None) -> str:
    fig, ax = plt.subplots(figsize=(5.4, 3.2))
    v = values[np.isfinite(values)]
    if water is not None:
        ax.hist(values[np.isfinite(values) & ~water], bins=120, alpha=0.6, label="reference: not water", color="#a16207")
        ax.hist(values[np.isfinite(values) & water], bins=120, alpha=0.6, label="reference: water", color="#2563eb")
    else:
        ax.hist(v, bins=120, color="#64748b")
    for i, (k, t) in enumerate(thresholds.items()):
        if t is not None:
            ax.axvline(t, color=["#dc2626", "#16a34a", "#9333ea", "#ea580c"][i % 4], ls="--", lw=1, label=f"{k}: {t:.2f}")
    ax.set_xlabel(xlabel)
    ax.set_ylabel("pixels")
    ax.set_title(title, fontsize=9)
    ax.legend(fontsize=7)
    return save(fig, path)


def line(x, series: dict[str, list], xlabel: str, ylabel: str, title: str, path: str | Path) -> str:
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    for k, ys in series.items():
        ax.plot(x, ys, marker="o", ms=3, label=k)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=9)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7)
    return save(fig, path)


def reliability(rows: list[dict], title: str, path: str | Path) -> str:
    fig, ax = plt.subplots(figsize=(3.8, 3.6))
    xs = [r["mean_forecast"] for r in rows if r["n"]]
    ys = [r["observed_frequency"] for r in rows if r["n"]]
    ax.plot([0, 1], [0, 1], "k--", lw=0.8, label="perfect reliability")
    ax.plot(xs, ys, "o-", label="model")
    ax.set_xlabel("forecast probability")
    ax.set_ylabel("observed frequency")
    ax.set_title(title, fontsize=9)
    ax.legend(fontsize=7)
    return save(fig, path)
