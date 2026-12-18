"""InfluxDB time-series writer (optional).

Activated by INFLUX_ENABLED=true. Requires influxdb-client:
    pip install influxdb-client

Measurement fields map 1:1 to the telemetry contract; device_id and meter
driver are stored as tags for cheap filtering.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

log = logging.getLogger(__name__)


class InfluxWriter:
    def __init__(self, url: str, token: str, org: str, bucket: str,
                 measurement: str):
        self._url = url
        self._token = token
        self._org = org
        self._bucket = bucket
        self._measurement = measurement
        self._client = None
        self._write_api = None

    def connect(self) -> bool:
        try:
            from influxdb_client import InfluxDBClient
            from influxdb_client.client.write_api import SYNCHRONOUS
        except ImportError:
            log.warning("influxdb-client not installed - Influx writes disabled")
            return False

        self._client = InfluxDBClient(
            url=self._url, token=self._token, org=self._org,
            timeout=5000,
        )
        self._write_api = self._client.write_api(write_options=SYNCHRONOUS)
        log.info("InfluxDB writer connected to %s bucket=%s",
                 self._url, self._bucket)
        return True

    def write_reading(self, payload: dict) -> None:
        if self._write_api is None:
            return
        try:
            from influxdb_client import Point
            from influxdb_client.client.write_api import WritePrecision
        except ImportError:
            return

        ts = payload.get("timestamp")
        if ts:
            dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        else:
            dt = datetime.now(timezone.utc)

        point = Point(self._measurement).time(dt, WritePrecision.NS)
        point.tag("device_id", payload.get("device_id", "unknown"))
        if payload.get("meter_driver"):
            point.tag("meter_driver", payload["meter_driver"])
        point.tag("measurement_status", payload.get("measurement_status", "ok"))

        fields = {
            "voltage": payload.get("voltage"),
            "current": payload.get("current"),
            "real_power_w": payload.get("real_power"),
            "apparent_power_va": payload.get("apparent_power"),
            "power_factor": payload.get("power_factor"),
            "frequency_hz": payload.get("frequency"),
            "energy_kwh": payload.get("energy_kwh"),
        }
        for name, value in fields.items():
            if value is not None:
                point.field(name, float(value))

        self._write_api.write(bucket=self._bucket, org=self._org, record=point)

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
