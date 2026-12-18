"""FastAPI application entry point."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api.routes import router
from .config import Settings, get_settings
from .database import get_db
from .services.influx_writer import InfluxWriter
from .services.mqtt_consumer import MqttConsumer


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    _configure_logging(settings.backend_log_level)
    log = logging.getLogger(__name__)

    # Ensure DB schema exists at startup.
    db = get_db(settings.database_url)

    # Optional MQTT ingestion thread.
    mqtt_consumer: MqttConsumer | None = None
    if settings.mqtt_enabled:
        mqtt_consumer = MqttConsumer(
            db=db,
            broker=settings.mqtt_broker,
            port=settings.mqtt_port,
            username=settings.mqtt_username,
            password=settings.mqtt_password,
            telemetry_topic=settings.mqtt_telemetry_topic,
            status_topic=settings.mqtt_status_topic,
            on_reading=_influx_writer.write_reading
            if _influx_writer else None,
        )
        mqtt_consumer.start()

    if _influx_writer:
        _influx_writer.connect()

    yield

    if mqtt_consumer:
        mqtt_consumer.stop()
    if _influx_writer:
        _influx_writer.close()


_influx_writer: InfluxWriter | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    global _influx_writer
    settings = settings or get_settings()
    _configure_logging(settings.backend_log_level)

    if settings.influx_enabled:
        _influx_writer = InfluxWriter(
            url=settings.influx_url,
            token=settings.influx_token,
            org=settings.influx_org,
            bucket=settings.influx_bucket,
            measurement=settings.influx_measurement,
        )
    else:
        _influx_writer = None

    app = FastAPI(
        title="Smart Home Energy Monitoring API",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(router)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
