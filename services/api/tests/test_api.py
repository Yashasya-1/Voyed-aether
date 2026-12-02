from datetime import UTC, datetime, timedelta

import httpx
import pytest

from .conftest import ANON_KEY, ORG_A, ORG_B, SERVICE_KEY, TEST_SECRET, USERS, auth, make_token


def _kp_payload(hours_ago=(9, 6, 3), kps=(2.0, 5.33, 3.0)):
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    return [{"time_tag": (now - timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%S"), "Kp": k, "a_running": 7, "station_count": 8}
            for h, k in zip(hours_ago, kps, strict=False)]


# --------------------------------------------------------------------- health / auth
def test_health_is_public(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


@pytest.mark.parametrize("path", ["/v1/me", "/v1/space-weather/kp", "/v1/orbital/positions", "/v1/system/modules", "/v1/system/status"])
def test_protected_endpoints_require_token(client, path):
    r = client.get(path)
    assert r.status_code == 401
    assert r.json()["detail"]["code"] == "unauthorized"


@pytest.mark.parametrize("kwargs,reason", [
    ({"exp_offset": -10}, "expired"),
    ({"aud": "anon"}, "wrong audience"),
    ({"iss": "https://evil.example/auth/v1"}, "wrong issuer"),
    ({"secret": "not-the-right-secret-0000000000000000000000"}, "bad signature"),
    ({"role": "service_role"}, "non-user role"),
])
def test_invalid_tokens_rejected(client, kwargs, reason):
    r = client.get("/v1/me", headers=auth("admin_a", **kwargs))
    assert r.status_code == 401, reason


def test_malformed_bearer(client):
    assert client.get("/v1/me", headers={"Authorization": "Bearer not.a.jwt"}).status_code == 401
    assert client.get("/v1/me", headers={"Authorization": "Basic abc"}).status_code == 401


def test_me_returns_rls_scoped_identity(client, fake_supabase):
    fake_supabase.calls.clear()   # ignore the start-up job-recovery call (service role, by design)
    r = client.get("/v1/me", headers=auth("admin_a"))
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == USERS["admin_a"] and body["is_super_admin"] is False
    assert body["memberships"] == [{"organisation_id": ORG_A, "role": "org_admin"}]
    # The API forwarded the USER's token (RLS applies), not the service key.
    assert all(SERVICE_KEY not in c.headers.get("authorization", "") for c in fake_supabase.calls)


def test_missing_supabase_configuration_is_understandable(env, client):
    from app import config
    env.delenv("SUPABASE_URL")
    config.get_settings.cache_clear()
    r = client.get("/v1/me", headers={"Authorization": f"Bearer {make_token(USERS['admin_a'])}"})
    assert r.status_code == 503
    assert r.json()["detail"]["code"] == "configuration_missing"
    assert "SUPABASE_URL" in r.json()["detail"]["message"]


# --------------------------------------------------------------------- space weather
def test_kp_success_has_provenance_and_class(client, set_upstream):
    set_upstream(lambda req: httpx.Response(200, json=_kp_payload()))
    r = client.get("/v1/space-weather/kp", headers=auth())
    assert r.status_code == 200
    b = r.json()
    assert b["status"] == "fresh" and b["data_class"] == "observed"
    assert b["provenance"]["url"].startswith("https://services.swpc.noaa.gov/")
    assert b["provenance"]["retrieved_at"]
    assert [p["g_scale"] for p in b["data"]["series"]] == [None, "G1", None]
    assert b["data"]["summary"]["max_24h"]["kp"] == pytest.approx(5.33)
    assert b["limitations"] and b["methodology"]


def test_kp_upstream_failure_never_fabricates(client, set_upstream):
    set_upstream(lambda req: httpx.Response(503, text="down"))
    r = client.get("/v1/space-weather/kp", headers=auth())
    assert r.status_code == 503
    b = r.json()
    assert b["status"] == "unavailable" and b["data"] is None and "could not be retrieved" in b["error"]


def test_kp_network_error_never_fabricates(client, set_upstream):
    def boom(req):
        raise httpx.ConnectError("no route", request=req)
    set_upstream(boom)
    r = client.get("/v1/space-weather/kp", headers=auth())
    assert r.status_code == 503 and r.json()["data"] is None


def test_kp_serves_last_good_value_marked_stale(client, set_upstream):
    from app.upstream import upstream
    set_upstream(lambda req: httpx.Response(200, json=_kp_payload()))
    assert client.get("/v1/space-weather/kp", headers=auth()).json()["status"] == "fresh"
    for e in upstream._cache.values():  # force cache expiry
        e.stored_monotonic -= 10**6
    set_upstream(lambda req: httpx.Response(500))
    b = client.get("/v1/space-weather/kp", headers=auth()).json()
    assert b["status"] == "stale" and any("last successful retrieval" in w for w in b["warnings"])
    assert len(b["data"]["series"]) == 3  # the original observations, unchanged


def test_kp_old_data_flagged_stale(client, set_upstream):
    set_upstream(lambda req: httpx.Response(200, json=_kp_payload(hours_ago=(30, 27, 24))))
    b = client.get("/v1/space-weather/kp", headers=auth()).json()
    assert b["status"] == "stale"


def test_kp_invalid_payload_rejected(client, set_upstream):
    set_upstream(lambda req: httpx.Response(200, json={"unexpected": True}))
    r = client.get("/v1/space-weather/kp", headers=auth())
    assert r.status_code == 502 and r.json()["status"] == "unavailable"


# --------------------------------------------------------------------- orbital
FIXTURE_OMM = {  # TEST FIXTURE — ISS-like elements, not a real published element set
    "OBJECT_NAME": "TEST-STATION", "OBJECT_ID": "1998-067A", "EPOCH": None, "MEAN_MOTION": 15.5,
    "ECCENTRICITY": 0.0006703, "INCLINATION": 51.6416, "RA_OF_ASC_NODE": 247.4627, "ARG_OF_PERICENTER": 130.536,
    "MEAN_ANOMALY": 325.0288, "EPHEMERIS_TYPE": 0, "CLASSIFICATION_TYPE": "U", "NORAD_CAT_ID": 25544,
    "ELEMENT_SET_NO": 999, "REV_AT_EPOCH": 12345, "BSTAR": 0.00030306, "MEAN_MOTION_DOT": 0.00016717, "MEAN_MOTION_DDOT": 0,
}


def _omm(age_days: float):
    epoch = datetime.now(UTC) - timedelta(days=age_days)
    return {**FIXTURE_OMM, "EPOCH": epoch.strftime("%Y-%m-%dT%H:%M:%S.%f")}


def test_orbital_positions_are_derived_estimates(client, set_upstream):
    seen = {}

    def handler(req):
        seen["params"] = dict(req.url.params)
        return httpx.Response(200, json=[_omm(0.5)])
    set_upstream(handler)
    r = client.get("/v1/orbital/positions?group=stations", headers=auth())
    assert r.status_code == 200
    b = r.json()
    assert b["data_class"] == "derived"  # never 'observed'
    assert seen["params"] == {"GROUP": "stations", "FORMAT": "json"}
    o = b["data"]["objects"][0]
    assert 380 < o["altitude_km"] < 460 and abs(o["latitude_deg"]) <= 51.7
    assert any("not tracking measurements" in lim for lim in b["limitations"])


def test_orbital_old_elements_warned(client, set_upstream):
    set_upstream(lambda req: httpx.Response(200, json=[_omm(10)]))
    b = client.get("/v1/orbital/positions", headers=auth()).json()
    assert any("older than 7 days" in w for w in b["warnings"])


def test_orbital_group_whitelist(client):
    assert client.get("/v1/orbital/positions?group=active", headers=auth()).status_code == 422


def test_orbital_tracks(client, set_upstream):
    set_upstream(lambda req: httpx.Response(200, json=[_omm(0.2)]))
    b = client.get("/v1/orbital/tracks?minutes_before=10&minutes_after=20&step_s=60", headers=auth()).json()
    assert len(b["data"]["objects"][0]["samples"]) == 31


def test_orbital_failure_is_unavailable(client, set_upstream):
    set_upstream(lambda req: httpx.Response(500))
    r = client.get("/v1/orbital/positions", headers=auth())
    assert r.status_code == 503 and r.json()["data"] is None


# --------------------------------------------------------------------- roles / admin
def test_modules_report_true_status(client):
    mods = {m["id"]: m["status"] for m in client.get("/v1/system/modules", headers=auth("viewer_a")).json()["modules"]}
    assert mods["infrastructure-risk"] == "planned"
    assert "validated" not in mods.values()  # nothing is claimed as validated in Phase 1


def test_diagnostics_super_admin_only(client):
    assert client.get("/v1/admin/diagnostics", headers=auth("admin_a")).status_code == 403
    r = client.get("/v1/admin/diagnostics", headers=auth("super"))
    assert r.status_code == 200
    text = r.text
    for secret in (SERVICE_KEY, TEST_SECRET, ANON_KEY):
        assert secret not in text  # presence is reported, values never are


def test_viewer_cannot_invite(client):
    r = client.post("/v1/admin/invitations", headers=auth("viewer_a"), json={"email": "x@example.com", "organisation_id": ORG_A})
    assert r.status_code == 403


def test_org_admin_cannot_invite_into_other_org(client):
    r = client.post("/v1/admin/invitations", headers=auth("admin_a"), json={"email": "x@example.com", "organisation_id": ORG_B})
    assert r.status_code == 403


def test_org_admin_can_invite_into_own_org(client, fake_supabase):
    r = client.post("/v1/admin/invitations", headers=auth("admin_a"),
                    json={"email": "new@example.com", "organisation_id": ORG_A, "role": "analyst"})
    assert r.status_code == 201 and r.json()["role"] == "analyst"
    assert SERVICE_KEY not in r.text
    assert any(c.url.path == "/auth/v1/invite" for c in fake_supabase.calls)


def test_super_admin_invite_without_service_key_is_clear_error(env, client):
    from app import config
    env.delenv("SUPABASE_SERVICE_ROLE_KEY")
    config.get_settings.cache_clear()
    r = client.post("/v1/admin/invitations", headers=auth("super"), json={"email": "n@example.com", "organisation_id": ORG_A})
    assert r.status_code == 503 and "SUPABASE_SERVICE_ROLE_KEY" in r.json()["detail"]["message"]


def test_invitation_validation(client):
    r = client.post("/v1/admin/invitations", headers=auth("super"), json={"email": "not-an-email", "organisation_id": ORG_A})
    assert r.status_code == 422
    r = client.post("/v1/admin/invitations", headers=auth("super"), json={"email": "a@example.com", "organisation_id": ORG_A, "role": "god"})
    assert r.status_code == 422


def test_cors_allows_only_configured_origin(client):
    ok = client.options("/v1/me", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "GET"})
    bad = client.options("/v1/me", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert "access-control-allow-origin" not in bad.headers
