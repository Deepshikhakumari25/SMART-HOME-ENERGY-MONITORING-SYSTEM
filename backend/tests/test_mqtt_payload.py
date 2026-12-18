"""MQTT payload parsing tests - validates raw JSON against the schema,
mirroring what MqttConsumer._on_message does."""

import json

import pytest
from pydantic import ValidationError

from app.models.schemas import TelemetryReading


def parse(payload: dict) -> TelemetryReading:
    return TelemetryReading.model_validate(json.loads(json.dumps(payload)))


def test_full_telemetry_payload():
    r = parse({
        "schema_version": "1.0",
        "device_id": "energy-node-001",
        "timestamp": "2026-12-18T10:00:00Z",
        "voltage": 230.1,
        "current": 3.9,
        "real_power": 850.0,
        "apparent_power": 900.0,
        "power_factor": 0.94,
        "frequency": 50.0,
        "energy_kwh": 42.5,
        "measurement_status": "ok",
    })
    assert r.device_id == "energy-node-001"


def test_malformed_json_rejected_at_parse_layer():
    with pytest.raises(json.JSONDecodeError):
        json.loads("{not json")


def test_missing_measurement_fields_allowed_when_degraded():
    r = parse({
        "schema_version": "1.0",
        "device_id": "energy-node-001",
        "measurement_status": "degraded",
        "consecutive_errors": 3,
    })
    assert r.measurement_status == "degraded"


def test_invalid_sensor_value_rejected():
    with pytest.raises(ValidationError):
        parse({
            "schema_version": "1.0",
            "device_id": "energy-node-001",
            "voltage": 9999.0,
        })
