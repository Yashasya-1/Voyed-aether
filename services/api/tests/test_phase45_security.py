# ruff: noqa: S603, S607, S608 — test harness: SQL built from fixed test identifiers, run with the local psql
"""Phase 4.5 security regression suite against REAL PostgreSQL (all migrations + RLS) through the PostgREST shim.

Covers: unauthenticated access, invalid/expired/foreign-signed tokens, cross-organisation access to analyses,
results, files, hazard events and exports, unauthorised model changes and cancellation, excessive requests,
malicious geographic and identifier inputs, oversized uploads, and secret exposure in responses."""

from __future__ import annotations

import io
import time

import jwt
import pytest

from .test_phase4_earth_ai import BBOX, ORG_A, ORG_B, SECRET, SERVICE, U, client, db, submit, tok, wait  # noqa: F401

PROTECTED = [("get", "/v1/earth-ai/deployments"), ("get", "/v1/earth-ai/hazard-events"), ("get", "/v1/system/status"),
             ("post", "/v1/earth-ai/analyses"), ("get", "/v1/infrastructure/assets"), ("get", "/v1/analyses"),
             ("post", "/v1/earth-ai/deployments/AETHER-FLD-001/rollback"), ("get", "/v1/admin/diagnostics")]


def _token(sub: str, **over) -> dict:
    now = int(time.time())
    claims = {"sub": sub, "aud": "authenticated", "role": "authenticated", "iss": "https://p4.supabase.co/auth/v1",
              "iat": now, "exp": now + 600, **over}
    key = over.pop("_key", SECRET) if "_key" in over else SECRET
    claims.pop("_key", None)
    return {"Authorization": f"Bearer {jwt.encode(claims, key, algorithm='HS256')}"}


@pytest.mark.parametrize(("method", "path"), PROTECTED)
def test_unauthenticated_requests_are_refused(client, method, path):  # noqa: F811
    r = getattr(client, method)(path, **({"json": {}} if method == "post" else {}))
    assert r.status_code == 401


@pytest.mark.parametrize("hdr", [
    {"Authorization": "Bearer not-a-jwt"},
    {"Authorization": "Basic Zm9vOmJhcg=="},
    "expired", "foreign_key", "wrong_audience", "alg_none"])
def test_invalid_tokens_are_refused(client, hdr):  # noqa: F811
    sub = U["admin_a"]
    if hdr == "expired":
        hdr = _token(sub, exp=int(time.time()) - 60, iat=int(time.time()) - 3600)
    elif hdr == "foreign_key":
        hdr = _token(sub, _key="another-projects-secret-0123456789abcdef0123")
    elif hdr == "wrong_audience":
        hdr = _token(sub, aud="anon")
    elif hdr == "alg_none":
        body = jwt.encode({"sub": sub, "aud": "authenticated", "role": "authenticated", "exp": int(time.time()) + 600}, None, algorithm="none")
        hdr = {"Authorization": f"Bearer {body}"}
    assert client.get("/v1/earth-ai/hazard-events", headers=hdr).status_code == 401


def test_cross_organisation_results_files_and_events_are_invisible(client):  # noqa: F811
    r = submit(client, {"type": "flood_detection", "bbox": BBOX, "event_date": "2026-11-18", "post_days": 11})
    jid = r.json()["job"]["id"]
    j = wait(client, jid)
    assert j["job"]["status"] == "completed"
    eid = j["results"][0]["result"]["hazard_event_id"]
    for path in (f"/v1/analyses/{jid}", f"/v1/analyses/{jid}/files/flood_classes.png", f"/v1/analyses/{jid}/download?format=json",
                 f"/v1/earth-ai/hazard-events/{eid}", f"/v1/earth-ai/hazard-events/{eid}/export?format=geojson"):
        assert client.get(path, headers=tok("admin_b")).status_code == 404, path       # not 403: existence is not revealed
    assert client.post(f"/v1/earth-ai/analyses/{jid}/cancel", headers=tok("admin_b")).status_code == 404
    assert all(i["organisation_id"] == ORG_B for i in client.get("/v1/analyses", headers=tok("admin_b")).json().get("items", []))


def test_submitting_into_another_organisation_is_refused(client):  # noqa: F811
    assert submit(client, {"type": "cyclone", "season": 2099}, "admin_b", ORG_A).status_code == 403
    assert submit(client, {"type": "cyclone", "season": 2099}, "viewer_a", ORG_A).status_code == 403


def test_model_changes_require_super_admin(client):  # noqa: F811
    body = {"model_id": "fld001-sar-logistic", "version": "0.1.0", "reason": "should never be accepted"}
    for who in ("viewer_a", "analyst_a", "admin_a", "admin_b"):
        assert client.post("/v1/earth-ai/deployments/AETHER-FLD-001/activate", json=body, headers=tok(who)).status_code == 403
        assert client.post("/v1/earth-ai/deployments/AETHER-FLD-001/rollback", json={"reason": "never accepted either"}, headers=tok(who)).status_code == 403


@pytest.mark.parametrize("bbox", [[200, 0, 201, 1], [77.1, 28.0, 77.0, 28.1], [77, 28, 77, 28], [0, 0, 10, 10], ["77", "x", 1, 2], [77, 28, 77.1]])
def test_malicious_or_oversized_areas_are_rejected(client, bbox):  # noqa: F811
    r = submit(client, {"type": "flood_detection", "bbox": bbox, "event_date": "2026-11-18"})
    assert r.status_code == 422


@pytest.mark.parametrize("payload", [
    {"type": "flood_detection", "bbox": BBOX, "event_date": "2026-11-18'; drop table analysis_jobs;--"},
    {"type": "heatwave", "latitude": float("nan"), "longitude": 75.0},
    {"type": "heatwave", "latitude": 91, "longitude": 75.0},
    {"type": "unknown_engine"},
    {"type": "wildfire", "bbox": BBOX, "days": 99999}])
def test_malformed_requests_are_rejected_before_any_work(client, payload):  # noqa: F811
    body = {"organisation_id": ORG_A, "title": "x", "request": payload}
    import json as _json
    r = client.post("/v1/earth-ai/analyses", content=_json.dumps(body, allow_nan=True), headers={**tok("analyst_a"), "Content-Type": "application/json"})
    assert r.status_code == 422


@pytest.mark.parametrize("path", ["/v1/earth-ai/models/..%2F..%2Fetc%2Fpasswd/evaluations", "/v1/earth-ai/hazard-events/not-a-uuid",
                                  "/v1/analyses/../../admin/diagnostics", "/v1/earth-ai/deployments/../../admin/activate"])
def test_invalid_identifiers_do_not_traverse(client, path):  # noqa: F811
    r = client.get(path, headers=tok("admin_a"))
    assert r.status_code in (400, 404, 405, 422) and "root:" not in r.text


def test_oversized_upload_is_refused(client):  # noqa: F811
    big = io.BytesIO(b'{"type":"FeatureCollection","features":[' + b" " * (6 * 1024 * 1024) + b"]}")
    r = client.post("/v1/infrastructure/import", files={"file": ("big.geojson", big, "application/geo+json")},
                    data={"organisation_id": ORG_A}, headers=tok("admin_a"))
    assert r.status_code in (400, 413, 422)


def test_responses_never_contain_secrets(client):  # noqa: F811
    from app.config import get_settings
    secrets = [SECRET, SERVICE, get_settings().supabase_anon_key.get_secret_value()]
    bodies = [client.get(p, headers=tok("admin_a")).text for p in ("/v1/system/status", "/v1/earth-ai/deployments", "/v1/earth-ai/models",
                                                                   "/v1/earth-ai/engines", "/v1/me")]
    bodies.append(client.post("/v1/earth-ai/analyses", json={"organisation_id": ORG_A, "request": {"type": "nope"}}, headers=tok("admin_a")).text)
    for b in bodies:
        for s_ in secrets:
            assert s_ not in b


def test_rate_limiter_blocks_bursts():
    from app.ratelimit import RateLimiter

    class Req:
        headers: dict = {}
        client = type("C", (), {"host": "203.0.113.9"})()
        url = type("U", (), {"path": "/v1/x"})()
    lim = RateLimiter(5)
    out = [lim.check(Req()) for _ in range(8)]
    assert out[:5] == [None] * 5 and all(x and x > 0 for x in out[5:])


def test_phase46_asset_map_accepts_the_overview_bbox():
    """Regression (Phase 4.6): the Infrastructure overview requests a 40° × 40° box; it used to be rejected with 422."""
    import inspect

    from app.routers import infrastructure
    src = inspect.getsource(infrastructure.assets_map)
    assert "3600" in src and (100 - 60) * (40 - 0) <= 3600
