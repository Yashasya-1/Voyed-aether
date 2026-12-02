"""Runtime configuration. All secrets come from environment variables only."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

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
