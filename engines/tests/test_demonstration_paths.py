"""Code-path tests for scripts/run_demonstrations.py using the labelled fixtures.

These prove the demonstration code runs end to end; they are NOT scientific validation (most fixtures are
SIMULATED). Only demo D uses transcribed real records (GFZ definitive Kp, Kyoto Dst excerpt), so only its
scientific assertion is checked here.
"""
import asyncio
import importlib.util
from pathlib import Path

from test_ingest import adapters

SPEC = importlib.util.spec_from_file_location("run_demonstrations", Path(__file__).parents[2] / "scripts" / "run_demonstrations.py")
demos = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(demos)


def _run(fn):
    ad, _ = adapters()
    return asyncio.run(fn(ad, Path("/nonexistent")))


def test_demo_c_code_path():
    r = _run(demos.demo_c)
    assert r["checks"] and "sw001" in r and r["summary"] != ""


def test_demo_d_reproduces_g5_from_transcribed_records():
    r = _run(demos.demo_d)
    by = {c["check"]: c for c in r["checks"]}
    g5 = next(c for name, c in by.items() if name.startswith("SW-001 classifies"))
    assert g5["passed"], g5
    assert next(c for name, c in by.items() if name.startswith("definitive Kp maximum"))["passed"]
    assert next(c for name, c in by.items() if name.startswith("transcribed GFZ fixture"))["passed"]


def test_demo_e_code_path():
    r = _run(demos.demo_e)
    assert r["satellites"] and any("params" in s for s in r["satellites"])
    assert next(c for c in r["checks"] if c["check"].startswith("Vallado"))["passed"]
