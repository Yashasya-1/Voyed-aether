"""Data envelope used by every scientific endpoint.

Every response states what kind of data it is (observed / forecast /
historical / simulated / derived), where it came from, when it was retrieved,
and whether it is fresh, stale or unavailable. There is no code path that
substitutes synthetic values for an unavailable upstream source.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Literal, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")
DataClass = Literal["observed", "forecast", "historical", "simulated", "derived"]
Freshness = Literal["fresh", "stale", "unavailable"]


class Provenance(BaseModel):
    source_id: str
    source_name: str
    provider: str
    url: str
    retrieved_at: datetime | None = None
    licence: str | None = None
    attribution: str | None = None


class Envelope(BaseModel, Generic[T]):
    status: Freshness
    data_class: DataClass
    data: T | None = None
    valid_time: datetime | None = Field(None, description="Valid time of the most recent value")
    provenance: Provenance
    methodology: str | None = None
    model: dict[str, Any] | None = None
    limitations: list[str] = []
    warnings: list[str] = []
    error: str | None = None
