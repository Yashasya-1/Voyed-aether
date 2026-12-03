"""Scientific model registry: model cards, statuses and safe artefact persistence.

Safety rule: no executable model artefact is loaded unless it is (1) recorded in the registry with its
SHA-256, (2) byte-identical to that hash, and (3) in a non-executable format —
* JSON for linear / logistic models and threshold algorithms;
* ``skops`` for tree ensembles, loaded with an explicit allow-list of scikit-learn/numpy types
  (``skops.io`` never unpickles arbitrary objects; anything outside the allow-list is refused).
Python ``pickle`` / ``joblib`` files are refused outright.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from .datasets import sha256_file

STATUSES = ("experimental", "trained", "software_tested", "scientifically_evaluated", "validated_within_scope", "deprecated", "blocked")
SAFE_SKOPS_TYPES = frozenset({
    "sklearn.linear_model._logistic.LogisticRegression",
    "sklearn.ensemble._forest.RandomForestClassifier", "sklearn.ensemble._forest.RandomForestRegressor",
    "sklearn.tree._classes.DecisionTreeClassifier", "sklearn.tree._classes.DecisionTreeRegressor",
    "sklearn.tree._tree.Tree",
    "sklearn.ensemble._hist_gradient_boosting.gradient_boosting.HistGradientBoostingClassifier",
    "sklearn.ensemble._hist_gradient_boosting.gradient_boosting.HistGradientBoostingRegressor",
    "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor",
    "sklearn.ensemble._hist_gradient_boosting.binning._BinMapper",
    "sklearn._loss.loss.HalfBinomialLoss", "sklearn._loss.loss.HalfSquaredError", "sklearn._loss.loss.PinballLoss",
    "sklearn._loss.link.LogitLink", "sklearn._loss.link.IdentityLink", "sklearn._loss.link.Interval",
    "sklearn.preprocessing._data.StandardScaler", "sklearn.pipeline.Pipeline",
    "numpy.dtype", "numpy.ndarray", "builtins.slice", "collections.OrderedDict",
    "numpy.random._mt19937.MT19937", "numpy.random.mtrand.RandomState",
})
REFUSED_SUFFIXES = (".pkl", ".pickle", ".joblib", ".pt", ".pth", ".h5")


class UnsafeArtefact(RuntimeError):
    pass


@dataclass
class ModelCard:
    model_id: str
    name: str
    version: str
    engine: str
    objective: str
    algorithm: str
    status: str
    feature_definitions: dict[str, str] = field(default_factory=dict)
    hyperparameters: dict[str, Any] = field(default_factory=dict)
    training_dataset: str | None = None            # dataset_id@version
    training_date: str | None = None
    validation_metrics: dict[str, Any] = field(default_factory=dict)
    geographic_validation_scope: str = "not validated"
    temporal_validation_scope: str = "not validated"
    computational_requirements: str = ""
    known_limitations: list[str] = field(default_factory=list)
    references: list[str] = field(default_factory=list)
    artefact: dict[str, Any] | None = None          # {"path", "format", "sha256", "bytes"}
    evidence: list[str] = field(default_factory=list)  # paths to experiment runs / reports
    input_schema: dict[str, Any] = field(default_factory=dict)  # s1_preprocessing.model_input_schema(); empty = not declared

    def __post_init__(self):
        if self.status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @property
    def key(self) -> str:
        return f"{self.model_id}@{self.version}"


# ----------------------------------------------------------------------------- artefacts
def save_linear(path: str | Path, coef: np.ndarray, intercept: float | np.ndarray, features: list[str], kind: str,
                scaler_mean: np.ndarray | None = None, scaler_scale: np.ndarray | None = None, extra: dict | None = None) -> dict[str, Any]:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    body = {"format": "aether-linear-v1", "kind": kind, "features": features, "coef": np.asarray(coef, float).ravel().tolist(),
            "intercept": float(np.asarray(intercept).ravel()[0]),
            "scaler_mean": None if scaler_mean is None else np.asarray(scaler_mean, float).tolist(),
            "scaler_scale": None if scaler_scale is None else np.asarray(scaler_scale, float).tolist(), "extra": extra or {}}
    p.write_text(json.dumps(body, indent=1))
    return {"path": str(p), "format": "json", "sha256": sha256_file(p), "bytes": p.stat().st_size}


class LinearModel:
    """Inference for JSON linear/logistic artefacts (no third-party deserialisation)."""

    def __init__(self, body: dict[str, Any]):
        if body.get("format") != "aether-linear-v1":
            raise UnsafeArtefact("unknown linear artefact format")
        self.kind, self.features = body["kind"], body["features"]
        self.coef, self.intercept = np.asarray(body["coef"], float), float(body["intercept"])
        self.mean = None if body["scaler_mean"] is None else np.asarray(body["scaler_mean"], float)
        self.scale = None if body["scaler_scale"] is None else np.asarray(body["scaler_scale"], float)

    def decision(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, float)
        if self.mean is not None:
            X = (X - self.mean) / self.scale
        return X @ self.coef + self.intercept

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        if self.kind != "logistic":
            raise ValueError("not a logistic model")
        z = np.clip(self.decision(X), -500, 500)
        return 1.0 / (1.0 + np.exp(-z))

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.decision(X) if self.kind == "linear" else (self.predict_proba(X) >= 0.5).astype(np.uint8)


def save_skops(path: str | Path, model: Any) -> dict[str, Any]:
    import skops.io as sio
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    sio.dump(model, p)
    untrusted = set(sio.get_untrusted_types(file=p)) - SAFE_SKOPS_TYPES
    if untrusted:
        p.unlink()
        raise UnsafeArtefact(f"model contains types outside the allow-list: {sorted(untrusted)}")
    return {"path": str(p), "format": "skops", "sha256": sha256_file(p), "bytes": p.stat().st_size}


PACKAGE_DIR = Path(__file__).resolve().parents[1]          # .../aether_engines
DEFAULT_REGISTRY = Path(__file__).resolve().parent / "models" / "registry.json"


def resolve_artefact_path(path: str | Path, root: str | Path | None = None) -> Path:
    """Registry paths are repository-relative ("engines/aether_engines/…"). In an installed package (API container)
    the same file lives under the package directory; both layouts resolve to the same verified file."""
    p = Path(path)
    if p.is_absolute():
        return p
    if root is not None and (Path(root) / p).exists():
        return Path(root) / p
    parts = p.parts
    if "aether_engines" in parts:
        q = PACKAGE_DIR.joinpath(*parts[parts.index("aether_engines") + 1:])
        if q.exists():
            return q
    return Path(root) / p if root is not None else p


def load_artefact(card: ModelCard, root: str | Path | None = None) -> Any:
    """Verify hash and format, then load. Raises UnsafeArtefact on any mismatch."""
    if not card.artefact:
        raise UnsafeArtefact(f"{card.key} has no registered artefact")
    p = resolve_artefact_path(card.artefact["path"], root)
    if p.suffix.lower() in REFUSED_SUFFIXES:
        raise UnsafeArtefact(f"refusing executable artefact format {p.suffix}")
    if not p.exists():
        raise UnsafeArtefact(f"artefact missing: {p.name}")
    digest = sha256_file(p)
    if digest != card.artefact["sha256"]:
        raise UnsafeArtefact(f"SHA-256 mismatch for {p.name}: registry {card.artefact['sha256'][:12]}…, file {digest[:12]}…")
    fmt = card.artefact["format"]
    if fmt == "json":
        return LinearModel(json.loads(p.read_text()))
    if fmt == "skops":
        import skops.io as sio
        untrusted = set(sio.get_untrusted_types(file=p))
        bad = untrusted - SAFE_SKOPS_TYPES
        if bad:
            raise UnsafeArtefact(f"artefact contains disallowed types: {sorted(bad)}")
        return sio.load(p, trusted=sorted(untrusted))
    raise UnsafeArtefact(f"unsupported artefact format {fmt}")


# ----------------------------------------------------------------------------- registry
class Registry:
    """JSON-file registry (one file, versioned in git). The database mirrors it for the web application."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.cards: dict[str, ModelCard] = {}
        if self.path.exists():
            for d in json.loads(self.path.read_text()).get("models", []):
                c = ModelCard(**d)
                self.cards[c.key] = c

    def register(self, card: ModelCard, replace: bool = False) -> ModelCard:
        if card.key in self.cards and not replace:
            raise ValueError(f"{card.key} already registered; bump the version")
        self.cards[card.key] = card
        return card

    def set_status(self, key: str, status: str, evidence: str | None = None) -> None:
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        c = self.cards[key]
        if status == "validated_within_scope" and (c.geographic_validation_scope == "not validated" or not c.validation_metrics):
            raise ValueError("'validated_within_scope' requires validation metrics and an explicit geographic scope")
        c.status = status
        if evidence:
            c.evidence.append(evidence)

    def latest(self, model_id: str) -> ModelCard | None:
        cands = [c for c in self.cards.values() if c.model_id == model_id and c.status != "deprecated"]
        return sorted(cands, key=lambda c: [int(x) if x.isdigit() else x for x in c.version.split(".")])[-1] if cands else None

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        body = {"updated_at": datetime.now(UTC).isoformat(), "models": [c.to_dict() for c in sorted(self.cards.values(), key=lambda c: c.key)]}
        self.path.write_text(json.dumps(body, indent=1, default=str) + "\n")
