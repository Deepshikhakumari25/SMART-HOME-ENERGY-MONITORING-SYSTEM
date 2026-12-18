"""MQTT telemetry ingestion.

Subscribes to the versioned telemetry/status topics and stores validated
payloads. Runs in a background thread when enabled via settings.

paho-mqtt is an OPTIONAL dependency - this module degrades to a no-op with a
clear log message when it is not installed or MQTT_ENABLED=false.
"""

from __future__ import annotations

import json
import logging
import threading
from typing import Callable, Optional

from ..database import Database
from ..models.schemas import DeviceStatus, TelemetryReading

log = logging.getLogger(__name__)


class MqttConsumer:
    def __init__(
        self,
        db: Database,
        broker: str,
        port: int,
        username: str,
        password: str,
        telemetry_topic: str,
        status_topic: str,
        on_reading: Optional[Callable[[dict], None]] = None,
    ):
        self._db = db
        self._broker = broker
        self._port = port
        self._username = username
        self._password = password
        self._telemetry_topic = telemetry_topic
        self._status_topic = status_topic
        self._on_reading = on_reading
        self._client = None
        self._thread: Optional[threading.Thread] = None
        self._stop = threading.Event()

    # ------------------------------------------------------------------
    def start(self) -> bool:
        try:
            import paho.mqtt.client as mqtt
        except ImportError:
            log.warning("paho-mqtt not installed - MQTT ingestion disabled")
            return False

        self._client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="energy-backend",
            clean_session=True,
        )
        if self._username:
            self._client.username_pw_set(self._username, self._password)
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message

        try:
            self._client.connect(self._broker, self._port, keepalive=30)
        except OSError as exc:
            log.error("MQTT connect failed: %s", exc)
            return False

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        log.info("MQTT consumer started on %s:%s", self._broker, self._port)
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._client is not None:
            self._client.disconnect()

    def _run(self) -> None:
        self._client.loop_forever()

    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        client.subscribe(self._telemetry_topic)
        client.subscribe(self._status_topic)
        log.info("MQTT connected; subscribed to %s and %s",
                 self._telemetry_topic, self._status_topic)

    def _on_message(self, client, userdata, msg) -> None:
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            log.warning("dropping malformed MQTT payload on %s: %s", msg.topic, exc)
            return

        try:
            if msg.topic == self._telemetry_topic:
                reading = TelemetryReading.model_validate(payload)
                stored = reading.model_dump(mode="json")
                self._db.insert_reading(stored)
                log.debug("stored reading from %s", reading.device_id)
                if self._on_reading:
                    try:
                        self._on_reading(stored)
                    except Exception as exc:
                        log.warning("post-store fan-out failed: %s", exc)
            elif msg.topic == self._status_topic:
                status = DeviceStatus.model_validate(payload)
                self._db.upsert_device_status(status.model_dump(mode="json"))
                log.debug("stored status for %s: %s",
                          status.device_id, status.status)
        except Exception as exc:  # pydantic ValidationError and DB errors
            log.warning("rejected payload on %s: %s", msg.topic, exc)
