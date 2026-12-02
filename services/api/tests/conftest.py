"""Test harness. Supabase and upstream science APIs are replaced with
httpx.MockTransport fakes; no network access is needed. All values returned
by the fakes are TEST FIXTURES, not real observations."""

from __future__ import annotations

import json
import time
from collections.abc import Callable

import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

TEST_URL = "https://test-project.supabase.co"
TEST_SECRET = "test-only-hs256-secret-not-used-anywhere-else-0123456789"
SERVICE_KEY = "test-service-role-key-SHOULD-NEVER-LEAK"
ANON_KEY = "test-anon-key"

USERS = {
    "super": "44444444-4444-4444-8444-444444444444",
    "admin_a": "11111111-1111-4111-8111-111111111111",
    "viewer_a": "22222222-2222-4222-8222-222222222222",
    "admin_b": "33333333-3333-4333-8333-333333333333",
}
ORG_A = "aaaaaaaa-0000-4000-a000-000000000001"
ORG_B = "bbbbbbbb-0000-4000-a000-000000000002"
MEMBERSHIPS = {
    USERS["admin_a"]: [{"organisation_id": ORG_A, "role": "org_admin"}],
    USERS["viewer_a"]: [{"organisation_id": ORG_A, "role": "viewer"}],
    USERS["admin_b"]: [{"organisation_id": ORG_B, "role": "org_admin"}],
    USERS["super"]: [],
}


def make_token(sub: str, *, exp_offset: int = 3600, aud: str = "authenticated", role: str = "authenticated",
               iss: str | None = None, secret: str = TEST_SECRET) -> str:
    now = int(time.time())
    return jwt.encode({"sub": sub, "aud": aud, "role": role, "iss": iss or f"{TEST_URL}/auth/v1",
                       "iat": now, "exp": now + exp_offset, "email": f"{sub[:4]}@test.local"}, secret, algorithm="HS256")


class FakeSupabase:
    """Emulates the PostgREST behaviour the API depends on (RLS outcome per user)."""

    def __init__(self):
        self.calls: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request)
        path = request.url.path
        token = request.headers.get("authorization", "").removeprefix("Bearer ")
        if path == "/auth/v1/health":
            return httpx.Response(200, json={"name": "GoTrue"})
        if path == "/auth/v1/invite":
            assert token == SERVICE_KEY
            return httpx.Response(200, json={"id": "99999999-9999-4999-8999-999999999999", "email": json.loads(request.content)["email"]})
        if path.startswith("/rest/v1/") and request.method == "POST":
            assert token == SERVICE_KEY
            return httpx.Response(201, json=[json.loads(request.content)])
        sub = jwt.decode(token, options={"verify_signature": False})["sub"]
        if path == "/rest/v1/profiles":
            return httpx.Response(200, json=[{"is_super_admin": sub == USERS["super"]}])
        if path == "/rest/v1/organisation_memberships":
            return httpx.Response(200, json=MEMBERSHIPS.get(sub, []))
        return httpx.Response(404, json={"message": "not found"})


@pytest.fixture
def env(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", TEST_URL)
    monkeypatch.setenv("SUPABASE_ANON_KEY", ANON_KEY)
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", SERVICE_KEY)
    monkeypatch.setenv("UPSTREAM_RETRIES", "2")
    yield monkeypatch


@pytest.fixture
def fake_supabase():
    return FakeSupabase()


@pytest.fixture
def client(env, fake_supabase):
    from app import config, supabase_rest
    from app.upstream import upstream
    config.get_settings.cache_clear()
    supabase_rest.set_transport(httpx.MockTransport(fake_supabase))
    upstream.clear()
    upstream._transport = None
    from app.main import create_app
    with TestClient(create_app()) as c:
        yield c
    supabase_rest.set_transport(None)
    upstream._transport = None
    upstream.clear()
    config.get_settings.cache_clear()


@pytest.fixture
def set_upstream() -> Callable[[Callable[[httpx.Request], httpx.Response]], None]:
    from app.upstream import upstream

    def _set(handler):
        upstream._transport = httpx.MockTransport(handler)
    return _set


def auth(who: str = "admin_a", **kw) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(USERS[who], **kw)}"}
