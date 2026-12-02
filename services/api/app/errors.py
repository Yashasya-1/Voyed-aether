"""Uniform, user-understandable error responses."""

from __future__ import annotations

from fastapi import HTTPException


class ConfigurationError(HTTPException):
    def __init__(self, missing: list[str], purpose: str):
        super().__init__(
            status_code=503,
            detail={
                "code": "configuration_missing",
                "message": f"{purpose} is not configured on the server. Set: {', '.join(missing)}.",
                "missing": missing,
            },
        )


def unauthorized(message: str = "Authentication required.") -> HTTPException:
    return HTTPException(401, detail={"code": "unauthorized", "message": message},
                         headers={"WWW-Authenticate": "Bearer"})


def forbidden(message: str = "You do not have permission to perform this action.") -> HTTPException:
    return HTTPException(403, detail={"code": "forbidden", "message": message})
