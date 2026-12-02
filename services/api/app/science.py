"""Uniform mapping of acquisition/engine failures to HTTP responses. Nothing here ever substitutes data."""

from __future__ import annotations

from collections.abc import Awaitable
from typing import Any

from aether_ingest import MissingCredentials, RateLimited, UpstreamUnavailable, ValidationFailed
from fastapi import HTTPException


async def call(coro: Awaitable[Any]) -> Any:
    try:
        return await coro
    except MissingCredentials as e:
        raise HTTPException(503, detail={"code": "credentials_missing", "status": "unavailable", "missing": e.names,
                                         "message": f"{e.source_id} is not configured on the server (missing {', '.join(e.names)}). No data is shown."}) from None
    except RateLimited as e:
        raise HTTPException(503, detail={"code": "upstream_rate_limited", "status": "unavailable", "message": str(e)}) from None
    except UpstreamUnavailable as e:
        raise HTTPException(503, detail={"code": "upstream_unavailable", "status": "unavailable", "message": str(e)}) from None
    except ValidationFailed as e:
        raise HTTPException(502, detail={"code": "upstream_invalid", "status": "unavailable", "message": f"Upstream data failed validation: {e}"}) from None
    except ValueError as e:
        raise HTTPException(422, detail={"code": "invalid_request", "message": str(e)}) from None
