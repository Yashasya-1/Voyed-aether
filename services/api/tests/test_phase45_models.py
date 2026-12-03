# ruff: noqa: S603, S607, S608 — test harness: SQL built from fixed test identifiers, run with the local psql
"""Phase 4.5 controlled model activation, compatibility gate and rollback, against REAL PostgreSQL (migrations + RLS)
through the PostgREST shim, with the synthetic Sentinel-1 reader of the Phase 4 tests (no network).

These are SOFTWARE tests of the mechanism. The 'compatible' model below is a synthetic RTC-schema artefact created
here; it is not a promoted scientific model and nothing here promotes one."""

from __future__ import annotations

import subprocess
from pathlib import Path

import numpy as np
import pytest

from .test_phase4_earth_ai import BBOX, U, client, db, submit, tok, wait  # noqa: F401 — fixtures re-used (new module-scoped instances)

ENGINE = "AETHER-FLD-001"
FLOOD = {"type": "flood_detection", "bbox": BBOX, "event_date": "2026-11-18"}


def q(db, sql: str) -> str:  # noqa: F811
    return subprocess.run(["psql", db.dsn, "-v", "ON_ERROR_STOP=1", "-qAt", "-c", sql], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture(autouse=True)
def _no_cache(monkeypatch):
    from app import earth_ai_service as svc
    monkeypatch.setattr(svc, "DEPLOY_TTL_S", 0.0)
    svc._DEPLOY_CACHE.clear()


def run_flood(client, **extra):  # noqa: F811
    r = submit(client, {**FLOOD, **extra})
    assert r.status_code == 202, r.text
    j = wait(client, r.json()["job"]["id"])
    assert j["job"]["status"] == "completed", j["job"].get("error")
    return j["results"][0]["result"]


def test_no_deployment_runs_the_baseline_and_says_so(client):  # noqa: F811
    res = run_flood(client)
    m = res["model"]
    assert m["active_deployment"] is None and m["applied"] == m["baseline"] == "fld001-sar-splitbased-otsu-vh" and m["not_applied_reasons"] == []


def test_activation_requires_super_admin_and_a_passing_decision(client, db):  # noqa: F811
    body = {"model_id": "fld001-sar-logistic", "version": "0.1.0", "reason": "attempted activation in a test"}
    assert client.post(f"/v1/earth-ai/deployments/{ENGINE}/activate", json=body, headers=tok("admin_a")).status_code == 403
    q(db, f"update public.profiles set is_super_admin = true where id = '{U['admin_b']}'")
    r = client.post(f"/v1/earth-ai/deployments/{ENGINE}/activate", json=body, headers=tok("admin_b"))
    assert r.status_code == 403 and "promotion decision" in r.text          # the database refuses: no evidence
    assert client.post("/v1/earth-ai/deployments/NOT-AN-ENGINE/activate", json=body, headers=tok("admin_b")).status_code in (400, 422)
    d = client.get("/v1/earth-ai/deployments", headers=tok("viewer_a")).json()
    assert d["status"] == "ok" and d["deployments"] == []


def test_activated_but_incompatible_model_is_not_applied(client, db):  # noqa: F811
    """The real Phase 4 logistic model was trained on GRD σ°; the API reads RTC γ°. Even if activated, it must not run."""
    q(db, f"update public.profiles set is_super_admin = true where id = '{U['admin_b']}'")
    q(db, """insert into public.model_promotion_decisions (model_id, version, decision, criteria, rule)
             values ('fld001-sar-logistic', '0.1.0', 'promoted', '{"all_pass": true, "note": "TEST ONLY"}', 'test fixture')""")
    r = client.post(f"/v1/earth-ai/deployments/{ENGINE}/activate", headers=tok("admin_b"),
                    json={"model_id": "fld001-sar-logistic", "version": "0.1.0", "reason": "compatibility gate test"})
    assert r.status_code == 200, r.text
    res = run_flood(client, post_days=7)
    m = res["model"]
    assert m["active_deployment"] == "fld001-sar-logistic@0.1.0" and m["applied"] == "fld001-sar-splitbased-otsu-vh"
    assert any("gamma0_terrain_flattened" in x for x in m["not_applied_reasons"])
    assert res["provenance"]["model"]["not_applied_reasons"]
    rb = client.post(f"/v1/earth-ai/deployments/{ENGINE}/rollback", headers=tok("admin_b"), json={"reason": "end of gate test"})
    assert rb.status_code == 200 and rb.json()["now_active"] == "built-in baseline"


def test_compatible_activated_model_is_applied_and_recorded(client, db, tmp_path, monkeypatch):  # noqa: F811
    from aether_engines.earth_ai import flood as FLD
    from aether_engines.earth_ai import model_registry as MR
    from aether_engines.earth_ai import s1_preprocessing as PP
    from app import earth_ai_service as svc

    # synthetic logistic model on the declared RTC schema: water if Lee-filtered VH < −18 dB
    coef = np.zeros(len(FLD.FEATURES))
    coef[list(FLD.FEATURES).index("vh_lee_db")] = -1.0
    art = MR.save_linear(tmp_path / "rtc_test.json", coef[None, :], np.array([-18.0]), list(FLD.FEATURES), "logistic", None, None)
    card = MR.ModelCard(model_id="fld001-sar-logistic", name="TEST rtc model", version="9.9.9-test", engine=ENGINE, objective="test",
                        algorithm="logistic", status="experimental", artefact={**art, "path": str(Path(art["path"]))},
                        input_schema=PP.model_input_schema(["s1-rtc-pc-gamma0-linear/1"], max_pixel_spacing_m=1000.0))
    reg = svc.model_registry()
    reg.register(card)
    monkeypatch.setattr(svc, "model_registry", lambda: reg)
    q(db, f"update public.profiles set is_super_admin = true where id = '{U['admin_b']}'")
    q(db, """insert into public.model_promotion_decisions (model_id, version, decision, criteria, rule)
             values ('fld001-sar-logistic', '9.9.9-test', 'promoted', '{"all_pass": true, "note": "TEST ONLY"}', 'test fixture')""")
    assert client.post(f"/v1/earth-ai/deployments/{ENGINE}/activate", headers=tok("admin_b"),
                       json={"model_id": "fld001-sar-logistic", "version": "9.9.9-test", "reason": "mechanism test (synthetic)"}).status_code == 200
    res = run_flood(client, post_days=8)
    m = res["model"]
    assert m["applied"] == "fld001-sar-logistic@9.9.9-test" and not m["not_applied_reasons"] and res["method"].startswith("learned model")
    assert res["change_detection"]["applied"] is False
    hz = q(db, f"select model_id || '@' || model_version from public.hazard_events where id = '{res['hazard_event_id']}'")
    assert hz == "fld001-sar-logistic@9.9.9-test"                        # every stored result records the model that produced it
    rb = client.post(f"/v1/earth-ai/deployments/{ENGINE}/rollback", headers=tok("admin_b"), json={"reason": "rollback after mechanism test"})
    assert rb.status_code == 200
    svc._DEPLOY_CACHE.clear()
    after = run_flood(client, post_days=9)["model"]
    assert after["applied"] != "fld001-sar-logistic@9.9.9-test"
    audit = q(db, "select count(*) from public.audit_logs where action in ('model.activate', 'model.rollback')")
    assert int(audit) >= 4
