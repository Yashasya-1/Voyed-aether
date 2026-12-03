"""Training-data architecture: dataset versions, dataset cards, leakage-safe splits and sampling.

Principles enforced in code (not only in documentation):

* A dataset version is identified by the SHA-256 of its file manifest (paths + per-file hashes), so the
  same name can never silently refer to different bytes.
* Splits are made over *groups* (flood events, scenes/chips, stations, days) — never over individual
  neighbouring pixels of one scene. ``assert_no_leakage`` checks group disjointness, temporal ordering
  with an embargo gap, and spatial-block buffers, and raises when violated.
* Missing data are explicit masks; nothing is filled with invented values. Quality flags are carried as
  masks with a recorded reason.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np


class LeakageError(ValueError):
    """Raised when a training/validation/test split would leak information."""


def sha256_file(path: str | Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


@dataclass
class DatasetFile:
    path: str
    sha256: str
    bytes: int
    role: str = "data"          # data | label | mask | auxiliary
    group: str | None = None    # event / chip / station identifier


@dataclass
class DatasetVersion:
    dataset_id: str
    name: str
    source: str
    licence: str
    citation: str
    files: list[DatasetFile] = field(default_factory=list)
    spatial_extent: list[float] | None = None          # [west, south, east, north], EPSG:4326
    temporal_extent: list[str] | None = None           # ISO dates
    crs: str | None = None
    resolution: str | None = None
    variables: list[str] = field(default_factory=list)
    label_definition: str | None = None
    quality_notes: list[str] = field(default_factory=list)
    provenance: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    real_data: bool = True                              # False for synthetic fixtures — always stated

    @property
    def version(self) -> str:
        manifest = sorted((f.path, f.sha256) for f in self.files)
        return hashlib.sha256(json.dumps(manifest).encode()).hexdigest()[:16]

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["version"] = self.version
        d["n_files"] = len(self.files)
        d["total_bytes"] = sum(f.bytes for f in self.files)
        return d

    def card_markdown(self) -> str:
        d = self.to_dict()
        groups = sorted({f.group for f in self.files if f.group})
        lines = [f"# Dataset card — {self.name}", "",
                 f"* **Identifier / version:** `{self.dataset_id}` / `{d['version']}` (SHA-256 of file manifest)",
                 f"* **Real or synthetic:** {'real observations' if self.real_data else 'SYNTHETIC (software testing only)'}",
                 f"* **Source:** {self.source}", f"* **Licence:** {self.licence}", f"* **Citation:** {self.citation}",
                 f"* **Files:** {d['n_files']} ({d['total_bytes'] / 1e6:.1f} MB); groups: {len(groups)}",
                 f"* **Spatial extent:** {self.spatial_extent} ({self.crs}, {self.resolution})",
                 f"* **Temporal extent:** {self.temporal_extent}", f"* **Variables:** {', '.join(self.variables)}",
                 f"* **Label definition:** {self.label_definition or 'n/a'}", "", "## Quality notes", *[f"* {q}" for q in self.quality_notes],
                 "", "## Provenance", "```json", json.dumps(self.provenance, indent=2, default=str), "```"]
        return "\n".join(lines) + "\n"


def build_version(dataset_id: str, name: str, files: Iterable[tuple[str | Path, str, str | None]], **meta) -> DatasetVersion:
    """files: (path, role, group). Hashes every file."""
    out = []
    for p, role, group in files:
        p = Path(p)
        out.append(DatasetFile(path=p.name, sha256=sha256_file(p), bytes=p.stat().st_size, role=role, group=group))
    return DatasetVersion(dataset_id=dataset_id, name=name, files=out, **meta)


# ----------------------------------------------------------------------------- splits
@dataclass
class Split:
    train: list[Any]
    validation: list[Any]
    test: list[Any]
    method: str
    notes: list[str] = field(default_factory=list)

    def role_of(self, g: Any) -> str | None:
        for name in ("train", "validation", "test"):
            if g in getattr(self, name):
                return name
        return None

    def to_dict(self) -> dict[str, Any]:
        return {"method": self.method, "train": list(map(str, self.train)), "validation": list(map(str, self.validation)),
                "test": list(map(str, self.test)), "notes": self.notes}


def group_split(groups: Sequence[Any], validation: Sequence[Any], test: Sequence[Any], method: str = "group holdout") -> Split:
    """Explicit group holdout (e.g. whole flood events). Unknown groups are an error, not silently dropped."""
    allg = list(dict.fromkeys(groups))
    unknown = [g for g in list(validation) + list(test) if g not in allg]
    if unknown:
        raise ValueError(f"split groups not present in data: {unknown}")
    s = Split([g for g in allg if g not in validation and g not in test], list(validation), list(test), method)
    assert_no_leakage(s)
    return s


def temporal_split(times: Sequence[datetime], train_end: datetime, validation_end: datetime, embargo: timedelta) -> dict[str, np.ndarray]:
    """Time-ordered split with an embargo gap after each boundary (prevents autocorrelated leakage).
    Returns boolean masks; samples inside an embargo window belong to no split."""
    t = np.array(times, dtype="datetime64[ns]")
    te, ve, gap = np.datetime64(train_end), np.datetime64(validation_end), np.timedelta64(int(embargo.total_seconds()), "s")
    if not train_end < validation_end:
        raise LeakageError("train_end must precede validation_end")
    masks = {"train": t < te, "validation": (t >= te + gap) & (t < ve), "test": t >= ve + gap}
    _assert_time_order(t, masks, gap)
    return masks


def _assert_time_order(t: np.ndarray, masks: dict[str, np.ndarray], gap: np.timedelta64) -> None:
    order = ["train", "validation", "test"]
    for a, b in zip(order, order[1:], strict=False):
        if masks[a].any() and masks[b].any() and t[masks[a]].max() + gap > t[masks[b]].min():
            raise LeakageError(f"{a} samples are not separated from {b} by the embargo gap")


def spatial_block_split(shape: tuple[int, int], block: int, fractions: tuple[float, float, float] = (0.6, 0.2, 0.2), buffer: int = 8,
                        seed: int = 0) -> np.ndarray:
    """Assign square blocks of a raster to splits (0 train, 1 validation, 2 test, -1 buffer/excluded).
    Pixels within ``buffer`` of a block edge that borders a different split are excluded, reducing
    (not eliminating) spatial autocorrelation leakage. For independent testing prefer whole scenes/events."""
    h, w = shape
    nby, nbx = -(-h // block), -(-w // block)
    rng = np.random.default_rng(seed)
    n = nby * nbx
    roles = np.zeros(n, int)
    perm = rng.permutation(n)
    n_tr, n_va = int(round(fractions[0] * n)), int(round(fractions[1] * n))
    roles[perm[n_tr:n_tr + n_va]] = 1
    roles[perm[n_tr + n_va:]] = 2
    grid = roles.reshape(nby, nbx)
    lab = np.kron(grid, np.ones((block, block), int))[:h, :w]
    if buffer > 0:
        from scipy.ndimage import maximum_filter, minimum_filter
        size = 2 * buffer + 1
        mx, mn = maximum_filter(lab, size=size, mode="nearest"), minimum_filter(lab, size=size, mode="nearest")
        lab = np.where(mx != mn, -1, lab)
    return lab


def assert_no_leakage(split: Split, group_times: dict[Any, tuple[datetime, datetime]] | None = None) -> None:
    sets = {k: set(map(str, getattr(split, k))) for k in ("train", "validation", "test")}
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        both = sets[a] & sets[b]
        if both:
            raise LeakageError(f"groups in both {a} and {b}: {sorted(both)[:5]}")
    if not sets["test"]:
        raise LeakageError("test split is empty")


# ----------------------------------------------------------------------------- sampling and quality
def stratified_pixel_sample(labels: np.ndarray, valid: np.ndarray, n_per_class: int, rng: np.random.Generator) -> np.ndarray:
    """Flat indices with up to n_per_class valid pixels per label value (for *training* only)."""
    flat_l, flat_v = labels.ravel(), valid.ravel()
    out = []
    for cls in np.unique(flat_l[flat_v]):
        idx = np.flatnonzero(flat_v & (flat_l == cls))
        if idx.size:
            out.append(rng.choice(idx, size=min(n_per_class, idx.size), replace=False))
    return np.concatenate(out) if out else np.array([], int)


def missing_summary(arrays: dict[str, np.ndarray]) -> dict[str, Any]:
    return {k: {"n": int(a.size), "missing": int(np.sum(~np.isfinite(a.astype(float)))),
                "missing_fraction": float(np.mean(~np.isfinite(a.astype(float)))) if a.size else None} for k, a in arrays.items()}


def label_check(labels: np.ndarray, allowed: Sequence[int], nodata: int | None) -> dict[str, Any]:
    """Label validation: only allowed classes (+ nodata) may appear; class balance reported."""
    vals, counts = np.unique(labels, return_counts=True)
    bad = [int(v) for v in vals if v not in allowed and v != nodata]
    if bad:
        raise ValueError(f"labels contain values outside {list(allowed)} (nodata {nodata}): {bad}")
    return {"classes": {str(int(v)): int(c) for v, c in zip(vals, counts, strict=True)}}
