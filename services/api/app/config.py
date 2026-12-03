"""Runtime configuration. All secrets come from environment variables only."""

from __future__ import annotations

import os
import tempfile
from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore", env_ignore_empty=True)  # blank dashboard fields = unset

    environment: str = Field("development", alias="AETHER_ENV")
    # Supabase
    supabase_url: str | None = Field(None, alias="SUPABASE_URL")
    supabase_anon_key: SecretStr | None = Field(None, alias="SUPABASE_ANON_KEY")  # publishable key
    supabase_service_role_key: SecretStr | None = Field(None, alias="SUPABASE_SERVICE_ROLE_KEY")
    # Legacy HS256 secret; leave unset if the project uses asymmetric JWT signing keys (JWKS).
    supabase_jwt_secret: SecretStr | None = Field(None, alias="SUPABASE_JWT_SECRET")
    jwt_audience: str = Field("authenticated", alias="SUPABASE_JWT_AUDIENCE")
    # Web
    cors_origins: str = Field("http://localhost:3000", alias="CORS_ORIGINS")
    public_site_url: str = Field("http://localhost:3000", alias="PUBLIC_SITE_URL")
    # Upstream data
    http_timeout_s: float = Field(10.0, alias="UPSTREAM_TIMEOUT_SECONDS")
    http_retries: int = Field(3, alias="UPSTREAM_RETRIES")
    user_agent: str = Field("VoyedAether/0.1 (+https://voyed.example; contact: ops@voyed.example)", alias="UPSTREAM_USER_AGENT")

    # Phase 2: scientific data & compute limits (sized for an 8 GB laptop / free-tier host)
    firms_map_key: SecretStr | None = Field(None, alias="FIRMS_MAP_KEY")
    max_concurrent_jobs: int = Field(2, alias="MAX_CONCURRENT_JOBS")
    worker_max_rss_mb: int = Field(380, alias="WORKER_MAX_RSS_MB")   # stop claiming new jobs above this process memory
    max_active_jobs_per_user: int = Field(2, alias="MAX_ACTIVE_JOBS_PER_USER")
    job_timeout_s: int = Field(180, alias="JOB_TIMEOUT_SECONDS")
    raster_cache_dir: str = Field(default_factory=lambda: os.path.join(tempfile.gettempdir(), "voyed-aether-rasters"), alias="RASTER_CACHE_DIR")
    raster_cache_max_mb: int = Field(500, alias="RASTER_CACHE_MAX_MB")
    raster_cache_ttl_hours: int = Field(24, alias="RASTER_CACHE_TTL_HOURS")
    http_cache_max_mb: int = Field(64, alias="HTTP_CACHE_MAX_MB")
    rate_limit_per_minute: int = Field(120, alias="RATE_LIMIT_PER_MINUTE")
    manual_refresh_cooldown_s: int = Field(60, alias="MANUAL_REFRESH_COOLDOWN_SECONDS")
    # Phase 3
    monitoring_cron_secret: SecretStr | None = Field(None, alias="MONITORING_CRON_SECRET")
    monitoring_batch_size: int = Field(10, alias="MONITORING_BATCH_SIZE")
    import_max_features: int = Field(1000, alias="IMPORT_MAX_FEATURES")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def jwt_issuer(self) -> str | None:
        return f"{self.supabase_url.rstrip('/')}/auth/v1" if self.supabase_url else None

    @property
    def auth_configured(self) -> bool:
        return bool(self.supabase_url and self.supabase_anon_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
