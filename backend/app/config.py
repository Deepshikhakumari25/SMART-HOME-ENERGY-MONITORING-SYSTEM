"""Application configuration via environment variables / .env file.

All secrets must come from environment variables - never hardcode them.
"""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    backend_log_level: str = "INFO"

    # Storage
    database_url: str = "sqlite:///./data/energy.db"

    # MQTT ingestion (optional - backend works without a broker)
    mqtt_enabled: bool = False
    mqtt_broker: str = "localhost"
    mqtt_port: int = 1883
    mqtt_username: str = ""
    mqtt_password: str = ""
    mqtt_telemetry_topic: str = "home/energy/v1/main"
    mqtt_status_topic: str = "home/energy/v1/node1/status"

    # InfluxDB (optional time-series sink)
    influx_enabled: bool = False
    influx_url: str = "http://localhost:8086"
    influx_token: str = ""
    influx_org: str = "home"
    influx_bucket: str = "energy"
    influx_measurement: str = "energy_reading"

    # ML / energy intelligence (Phase 3)
    ml_model_dir: str = "./data/models"
    ml_min_hours_model: int = 336      # 14 days of hourly data for ML model
    ml_min_hours_baseline: int = 48    # 2 days for seasonal-naive baseline
    ml_stale_seconds: int = 600        # telemetry older than this = stale
    # Optional tariff for savings estimates - NEVER invented. If unset,
    # recommendations report energy deltas only, no money estimates.
    energy_price_per_kwh: Optional[float] = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
