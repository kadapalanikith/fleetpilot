from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=("../../.env", ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "FleetPilot"
    app_env: Literal["development", "test", "staging", "production"] = "development"
    app_debug: bool = False
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    database_url: str = (
        "postgresql+asyncpg://fleetpilot:fleetpilot_dev_password@localhost:5432/fleetpilot"
    )
    migration_database_url: str | None = None
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    redis_url: str = "redis://localhost:6379/0"

    traccar_base_url: str = "http://localhost:8082"
    traccar_api_email: str = "admin@fleetpilot.local"
    traccar_api_password: str = "FleetPilotTraccar2026!"
    traccar_timeout_seconds: float = 10.0
    traccar_max_retries: int = 2
    traccar_sync_enabled: bool = True
    traccar_ws_enabled: bool = False
    traccar_ws_reconnect_min_seconds: float = 1.0
    traccar_ws_reconnect_max_seconds: float = 30.0

    position_live_threshold_seconds: int = 120
    position_delayed_threshold_seconds: int = 900
    position_stale_threshold_seconds: int = 3600
    position_moving_speed_kmh: float = 3.0
    position_retention_days: int = 90

    trip_min_distance_km: float = 0.1
    trip_stop_duration_seconds: int = 180
    trip_max_gap_seconds: int = 900
    alert_speed_threshold_kmh: float = 110.0
    alert_cooldown_seconds: int = 300
    geofence_exit_hysteresis_m: float = 15.0

    jwt_secret_key: str = Field(
        default="replace-with-a-strong-random-64-char-secret-in-production-dev-only",
        min_length=32,
    )
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 14

    cookie_secure: bool = False
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cookie_domain: str | None = None
    access_cookie_name: str = "fp_access_token"
    refresh_cookie_name: str = "fp_refresh_token"

    rate_limit_enabled: bool = True
    auth_rate_limit_max_requests: int = 15
    auth_rate_limit_window_seconds: int = 60

    @field_validator("cookie_domain", mode="before")
    @classmethod
    def empty_str_to_none(cls, value: str | None) -> str | None:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def effective_migration_database_url(self) -> str:
        return self.migration_database_url or self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()
