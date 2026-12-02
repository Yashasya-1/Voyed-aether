"""Voyed Aether scientific engines.

Engines are pure functions: no network access, no database access, no global
state. Data acquisition lives in services/api; engines receive validated inputs
and return results together with the methodology and limitations that apply.
"""

from .registry import ENGINE_REGISTRY, EngineInfo

__all__ = ["ENGINE_REGISTRY", "EngineInfo"]
__version__ = "0.1.0"
