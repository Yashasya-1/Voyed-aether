"""Minimal Supabase Data API (PostgREST) and Auth Admin client.

* `select*`/`rpc` calls forward the END USER's access token, so Postgres RLS
  decides what is visible.
* `admin_*` calls use the service-role key and exist only for narrowly scoped,
  explicitly authorised administrative actions (inviting users). The key is
  read from the environment on the server and is never returned to clients.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import HTTPException

from .config import Settings
from .errors import ConfigurationError

_transport: httpx.AsyncBaseTransport | None = None  # overridable in tests


def set_transport(t: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = t


class SupabaseRest:
    def __init__(self, settings: Settings):
        if not settings.supabase_url or not settings.supabase_anon_key:
            raise ConfigurationError([n for n, v in (("SUPABASE_URL", settings.supabase_url),
                                                     ("SUPABASE_ANON_KEY", settings.supabase_anon_key)) if not v],
                                     "Supabase database access")
        self.s = settings
        self.base = settings.supabase_url.rstrip("/")

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=10, transport=_transport)

    def _headers(self, token: str, key: str | None = None) -> dict[str, str]:
        return {"apikey": key or self.s.supabase_anon_key.get_secret_value(),  # type: ignore[union-attr]
                "Authorization": f"Bearer {token}", "Accept": "application/json"}

    @staticmethod
    def _raise(r: httpx.Response) -> None:
        if r.status_code >= 400:
            try:
                body = r.json()
            except ValueError:
                body = {"message": r.text[:300]}
            status = r.status_code if r.status_code in (400, 401, 403, 404, 409, 422) else 502
            raise HTTPException(status, detail={"code": "supabase_error", "message": body.get("message") or body.get("msg") or str(body)})

    async def select(self, token: str, table: str, params: dict[str, str]) -> list[dict[str, Any]]:
        async with self._client() as c:
            r = await c.get(f"{self.base}/rest/v1/{table}", params=params, headers=self._headers(token))
        self._raise(r)
        return r.json()

    async def select_one(self, token: str, table: str, params: dict[str, str]) -> dict[str, Any] | None:
        rows = await self.select(token, table, {**params, "limit": "1"})
        return rows[0] if rows else None

    async def rpc(self, token: str, fn: str, args: dict[str, Any]) -> Any:
        async with self._client() as c:
            r = await c.post(f"{self.base}/rest/v1/rpc/{fn}", json=args, headers=self._headers(token))
        self._raise(r)
        return r.json()

    # ---- service-role operations (server-only) ----
    def _service_key(self) -> str:
        if not self.s.supabase_service_role_key:
            raise ConfigurationError(["SUPABASE_SERVICE_ROLE_KEY"], "User invitation")
        return self.s.supabase_service_role_key.get_secret_value()

    async def admin_invite(self, email: str, redirect_to: str, metadata: dict[str, Any]) -> dict[str, Any]:
        key = self._service_key()
        async with self._client() as c:
            r = await c.post(f"{self.base}/auth/v1/invite", params={"redirect_to": redirect_to},
                             json={"email": email, "data": metadata}, headers=self._headers(key, key))
        self._raise(r)
        return r.json()

    async def admin_insert(self, table: str, row: dict[str, Any], upsert: bool = False) -> list[dict[str, Any]]:
        key = self._service_key()
        headers = {**self._headers(key, key), "Prefer": "return=representation" + (",resolution=merge-duplicates" if upsert else "")}
        async with self._client() as c:
            r = await c.post(f"{self.base}/rest/v1/{table}", json=row, headers=headers)
        self._raise(r)
        return r.json()

    # ---- user-token writes (RLS decides) ----
    async def insert(self, token: str, table: str, row: dict[str, Any]) -> list[dict[str, Any]]:
        async with self._client() as c:
            r = await c.post(f"{self.base}/rest/v1/{table}", json=row, headers={**self._headers(token), "Prefer": "return=representation"})
        self._raise(r)
        return r.json()

    async def upsert(self, token: str, table: str, rows: list[dict[str, Any]], on_conflict: str) -> list[dict[str, Any]]:
        async with self._client() as c:
            r = await c.post(f"{self.base}/rest/v1/{table}", params={"on_conflict": on_conflict}, json=rows,
                             headers={**self._headers(token), "Prefer": "return=representation,resolution=merge-duplicates"})
        self._raise(r)
        return r.json()

    async def delete(self, token: str, table: str, filters: dict[str, str]) -> list[dict[str, Any]]:
        async with self._client() as c:
            r = await c.delete(f"{self.base}/rest/v1/{table}", params=filters, headers={**self._headers(token), "Prefer": "return=representation"})
        self._raise(r)
        return r.json()

    async def patch(self, token: str, table: str, filters: dict[str, str], row: dict[str, Any]) -> list[dict[str, Any]]:
        async with self._client() as c:
            r = await c.patch(f"{self.base}/rest/v1/{table}", params=filters, json=row, headers={**self._headers(token), "Prefer": "return=representation"})
        self._raise(r)
        return r.json()

    # ---- service-role writes for engine outputs (never for reading tenant data on a user's behalf) ----
    async def admin_patch(self, table: str, filters: dict[str, str], row: dict[str, Any]) -> None:
        key = self._service_key()
        async with self._client() as c:
            r = await c.patch(f"{self.base}/rest/v1/{table}", params=filters, json=row, headers={**self._headers(key, key), "Prefer": "return=minimal"})
        self._raise(r)

    async def admin_select(self, table: str, params: dict[str, str]) -> list[dict[str, Any]]:
        """Service-role read. Only for server-side jobs with no user (scheduled monitoring) and for dedup checks after the
        caller's access to the asset was already verified with their own token. Never returns rows to an unauthenticated caller."""
        key = self._service_key()
        async with self._client() as c:
            r = await c.get(f"{self.base}/rest/v1/{table}", params=params, headers=self._headers(key, key))
        self._raise(r)
        return r.json()

    async def admin_rpc(self, fn: str, args: dict[str, Any]) -> Any:
        """Service-role RPC (job queue functions that only the service role may execute)."""
        key = self._service_key()
        async with self._client() as c:
            r = await c.post(f"{self.base}/rest/v1/rpc/{fn}", json=args, headers=self._headers(key, key))
        self._raise(r)
        return r.json()

    async def admin_delete(self, table: str, filters: dict[str, str]) -> None:
        key = self._service_key()
        async with self._client() as c:
            r = await c.delete(f"{self.base}/rest/v1/{table}", params=filters, headers={**self._headers(key, key), "Prefer": "return=minimal"})
        self._raise(r)

    def has_service_key(self) -> bool:
        return bool(self.s.supabase_service_role_key)
