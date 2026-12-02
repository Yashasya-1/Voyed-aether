"""Adapter contract shared by every provider."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ..model import Provenance
from ..net import HttpClient, MissingCredentials, redact


@dataclass(frozen=True)
class SourceInfo:
    source_id: str
    name: str
    provider: str
    dataset: str
    underlying_system: str
    licence: str
    attribution: str
    commercial_use: str
    domains: tuple[str, ...]
    docs_url: str
    update_frequency: str
    latency: str
    resolution: str
    formats: tuple[str, ...]
    variables: tuple[str, ...]
    requires: tuple[str, ...] = ()            # env var names of required credentials
    registration: str = "none"
    probe_url: str | None = None              # cheap request used by the connectivity diagnostic
    notes: str = ""

    def to_dict(self) -> dict[str, Any]:
        d = dict(self.__dict__)
        for k in ("domains", "formats", "variables", "requires"):
            d[k] = list(d[k])
        return d


@dataclass
class AdapterContext:
    http: HttpClient
    credentials: dict[str, str] = field(default_factory=dict)  # values never logged or returned


class Adapter:
    info: SourceInfo

    def __init__(self, ctx: AdapterContext):
        self.ctx = ctx

    @property
    def http(self) -> HttpClient:
        return self.ctx.http

    def missing_credentials(self) -> list[str]:
        return [n for n in self.info.requires if not self.ctx.credentials.get(n)]

    def require_credentials(self) -> None:
        missing = self.missing_credentials()
        if missing:
            raise MissingCredentials(self.info.source_id, missing)

    def provenance(self, url: str, retrieved_at: datetime | None, from_cache: bool, dataset: str | None = None,
                   underlying: str | None = None) -> Provenance:
        return Provenance(
            source_id=self.info.source_id, provider=self.info.provider, dataset=dataset or self.info.dataset,
            url=redact(url), retrieved_at=retrieved_at or datetime.now(UTC), licence=self.info.licence,
            attribution=self.info.attribution, underlying_system=underlying or self.info.underlying_system, from_cache=from_cache,
        )


def parse_time(value: Any) -> datetime:
    """Parse provider timestamps into aware UTC datetimes. Naive values are UTC by provider contract."""
    s = str(value).strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    if "." in s:
        head, _, tail = s.partition(".")
        frac = "".join(ch for ch in tail if ch.isdigit())[:6]
        tz = tail[len("".join(ch for ch in tail if ch.isdigit())):]
        s = f"{head}.{frac}{tz}" if frac else head + tz
    dt = datetime.fromisoformat(s)
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
