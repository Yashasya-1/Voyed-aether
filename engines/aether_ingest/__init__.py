"""Voyed Aether data acquisition layer.

Adapters retrieve, validate and standardise provider data into the internal
model (``aether_ingest.model``). Scientific engines (``aether_engines``) never
import from here and never touch the network.
"""

from __future__ import annotations

import os

from .adapters.atmosphere import NasaPowerAdapter, OpenMeteoAdapter
from .adapters.base import Adapter, AdapterContext, SourceInfo
from .adapters.earth_ai import GlofasAdapter, IbtracsAdapter, PlanetaryComputerAdapter
from .adapters.earth_observation import EarthSearchAdapter, FirmsAdapter
from .adapters.indices import GfzKpAdapter, KyotoDstAdapter
from .adapters.space_assets import CelesTrakAdapter, SdoAdapter
from .adapters.swpc import SwpcAdapter
from .net import HttpClient, HttpConfig, IngestError, MissingCredentials, RateLimited, UpstreamUnavailable, ValidationFailed

ADAPTERS: dict[str, type[Adapter]] = {a.info.source_id: a for a in (
    SwpcAdapter, GfzKpAdapter, KyotoDstAdapter, SdoAdapter, CelesTrakAdapter,
    OpenMeteoAdapter, NasaPowerAdapter, FirmsAdapter, EarthSearchAdapter,
    PlanetaryComputerAdapter, GlofasAdapter, IbtracsAdapter,
)}

# Catalogued but deliberately NOT integrated in Phase 2 (account / licence review required).
NOT_INTEGRATED: list[dict] = [
    {"source_id": "nasa-gpm-imerg", "name": "GPM IMERG precipitation", "provider": "NASA GES DISC", "blocker": "Requires NASA Earthdata Login (free account); deferred until credentials exist",
     "domains": ["urs.earthdata.nasa.gov", "gpm1.gesdisc.eosdis.nasa.gov"]},
    {"source_id": "nasa-modis-viirs-lst", "name": "MODIS/VIIRS land surface temperature & vegetation", "provider": "NASA LP DAAC", "blocker": "Requires Earthdata Login",
     "domains": ["urs.earthdata.nasa.gov", "data.lpdaac.earthdatacloud.nasa.gov"]},
    {"source_id": "noaa-goes-abi", "name": "GOES ABI imagery", "provider": "NOAA (AWS Open Data)", "blocker": "No coverage of India; Himawari/INSAT preferred — deferred"},
    {"source_id": "eumetsat", "name": "Meteosat imagery", "provider": "EUMETSAT", "blocker": "Account and data-policy review required"},
    {"source_id": "himawari", "name": "Himawari-9 imagery", "provider": "JMA (via NOAA AWS Open Data)", "blocker": "Deferred: large full-disk files; Phase 3 candidate for India coverage"},
    {"source_id": "ecmwf-cds", "name": "Copernicus Climate Data Store (ERA5 native)", "provider": "ECMWF / C3S", "blocker": "Account + licence acceptance; ERA5 accessed via Open-Meteo archive instead (non-commercial)"},
    {"source_id": "isro-mosdac", "name": "MOSDAC / INSAT-3D/3DR", "provider": "ISRO SAC", "blocker": "Registration and data-policy approval required; commercial use unclear"},
    {"source_id": "nasa-smap", "name": "SMAP soil moisture", "provider": "NASA NSIDC DAAC", "blocker": "Requires Earthdata Login; model soil moisture (ERA5-Land via Open-Meteo) used instead, labelled as model output",
     "domains": ["urs.earthdata.nasa.gov", "n5eil01u.ecs.nsidc.org"]},
    {"source_id": "global-flood-database", "name": "Global Flood Database (Tellman et al. 2021)", "provider": "Cloud to Street / Google Earth Engine", "blocker": "Distributed through Google Earth Engine (account + terms); not integrated",
     "domains": ["earthengine.google.com"]},
    {"source_id": "copernicus-ems", "name": "Copernicus EMS rapid mapping products", "provider": "European Commission JRC", "blocker": "Per-activation vector products; no stable bulk API verified — used manually as references in case studies",
     "domains": ["emergency.copernicus.eu"]},
    {"source_id": "soilgrids", "name": "SoilGrids 250 m", "provider": "ISRIC", "blocker": "Not required by the Phase 4 engines implemented; deferred",
     "domains": ["rest.isric.org"]},
    {"source_id": "nasa-omniweb", "name": "OMNI solar wind (historical)", "provider": "NASA GSFC SPDF", "blocker": "Deferred to Phase 5 historical analysis"},
    {"source_id": "soho", "name": "SOHO LASCO/EIT", "provider": "ESA/NASA", "blocker": "Deferred; SDO covers Phase 2 imagery needs"},
]


def credentials_from_env() -> dict[str, str]:
    return {k: v for k in ("FIRMS_MAP_KEY", "EARTHDATA_TOKEN") if (v := os.environ.get(k))}


def build_adapters(http: HttpClient | None = None, credentials: dict[str, str] | None = None) -> dict[str, Adapter]:
    ctx = AdapterContext(http or HttpClient(), credentials if credentials is not None else credentials_from_env())
    return {sid: cls(ctx) for sid, cls in ADAPTERS.items()}


__all__ = ["ADAPTERS", "NOT_INTEGRATED", "Adapter", "AdapterContext", "HttpClient", "HttpConfig", "IngestError", "MissingCredentials",
           "RateLimited", "SourceInfo", "UpstreamUnavailable", "ValidationFailed", "build_adapters", "credentials_from_env"]
