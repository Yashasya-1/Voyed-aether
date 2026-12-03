"""Lightweight, reproducible experiment tracking (no paid services).

Each run writes ``<root>/<UTCstamp>_<name>/`` containing:
  config.json      — configuration, seed, dataset identifiers/versions
  hardware.json    — CPU, RAM, OS, Python and library versions
  log.txt          — timestamped log lines
  metrics.json     — evaluation results (written by the experiment)
  resources.json   — wall time, CPU time, peak RSS per stage
  plots/           — figures (PNG)
  models/          — artefacts (JSON / skops only)
"""

from __future__ import annotations

import json
import os
import platform
import random
import resource
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np


def set_seeds(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)  # noqa: NPY002 — legacy global seed for libraries that still use it
    os.environ["PYTHONHASHSEED"] = str(seed)


def peak_rss_mb() -> float:
    r = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return r / 1024.0 if sys.platform != "darwin" else r / (1024.0 * 1024.0)


def hardware_info() -> dict[str, Any]:
    mem = None
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal"):
                mem = round(int(line.split()[1]) / 1024 / 1024, 2)
    except OSError:
        pass
    cpu = platform.processor()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    libs = {}
    for name in ("numpy", "scipy", "sklearn", "rasterio", "shapely", "pyproj", "skops"):
        try:
            libs[name] = __import__(name).__version__
        except Exception:  # noqa: BLE001
            libs[name] = None
    return {"cpu": cpu, "logical_cpus": os.cpu_count(), "ram_gb": mem, "os": platform.platform(), "python": sys.version.split()[0],
            "libraries": libs, "gpu": None}


class Experiment:
    def __init__(self, root: str | Path, name: str, config: dict[str, Any], seed: int = 42):
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        self.dir = Path(root) / f"{stamp}_{name}"
        (self.dir / "plots").mkdir(parents=True, exist_ok=True)
        (self.dir / "models").mkdir(exist_ok=True)
        self.name, self.seed = name, seed
        self.resources: dict[str, Any] = {}
        self.metrics: dict[str, Any] = {}
        set_seeds(seed)
        self._write("config.json", {"name": name, "seed": seed, "started_at": datetime.now(UTC).isoformat(), **config})
        self._write("hardware.json", hardware_info())
        self.log(f"experiment {name} started (seed {seed})")

    def _write(self, fname: str, obj: Any) -> None:
        (self.dir / fname).write_text(json.dumps(obj, indent=1, default=str) + "\n")

    def log(self, msg: str) -> None:
        with open(self.dir / "log.txt", "a") as f:
            f.write(f"{datetime.now(UTC).isoformat()} {msg}\n")

    @contextmanager
    def stage(self, name: str):
        t0, c0 = time.perf_counter(), time.process_time()
        self.log(f"stage {name} start")
        try:
            yield
        finally:
            self.resources[name] = {"wall_s": round(time.perf_counter() - t0, 3), "cpu_s": round(time.process_time() - c0, 3),
                                    "peak_rss_mb_process": round(peak_rss_mb(), 1)}
            self.log(f"stage {name} done {self.resources[name]}")
            self._write("resources.json", self.resources)

    def record(self, key: str, value: Any) -> None:
        self.metrics[key] = value
        self._write("metrics.json", self.metrics)

    def finish(self) -> Path:
        self.metrics.setdefault("_finished_at", datetime.now(UTC).isoformat())
        self._write("metrics.json", self.metrics)
        self.log("experiment finished")
        return self.dir
