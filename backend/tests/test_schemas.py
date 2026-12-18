"""Telemetry schema validation tests."""

import pytest
from pydantic import ValidationError

from app.models.schemas import DeviceStatus, TelemetryReading

VALID_PAYLOAD = {
    "schema_version": "1.0",
    "device_id": "energy-node-001",
    "device_name": "Main Energy Monitor",
    "firmware_version": "1.0.0",
    "meter_driver": "sdm120",
    "timestamp": "2026-12-18T10:00:00Z",
    "time_source": "ntp",
    "uptime_ms": 12345,
    "wifi": True,
    "measurement_status": "ok",
    "voltage": 230.4,
    "current": 4.35,
    "real_power": 977.5,
    "apparent_power": 1002.24,
    "power_factor": 0.975,
    "frequency": 50.0,
    "energy_kwh": 12.45,
}


def test_valid_payload():
    r = TelemetryReading.model_validate(VALID_PAYLOAD)
    assert r.device_id == "energy-node-001"
    assert r.real_power == 977.5
    assert r.energy_kwh == 12.45


def test_missing_required_device_id():
    p = dict(VALID_PAYLOAD)
    del p["device_id"]
    with pytest.raises(ValidationError):
        TelemetryReading.model_validate(p)


def test_degraded_payload_without_measurements():
    p = {
        "schema_version": "1.0",
        "device_id": "energy-node-001",
        "measurement_status": "degraded",
        "consecutive_errors": 5,
    }
    r = TelemetryReading.model_validate(p)
    assert r.voltage is None
    assert r.real_power is None


@pytest.mark.parametrize("field,value", [
    ("voltage", -1.0),
    ("voltage", 500.0),
    ("current", 600.0),
    ("power_factor", 2.0),
    ("frequency", 200.0),
    ("energy_kwh", -0.5),
])
def test_implausible_readings_rejected(field, value):
    p = dict(VALID_PAYLOAD)
    p[field] = value
    with pytest.raises(ValidationError):
        TelemetryReading.model_validate(p)


def test_bad_schema_version_rejected():
    p = dict(VALID_PAYLOAD)
    p["schema_version"] = "abc"
    with pytest.raises(ValidationError):
        TelemetryReading.model_validate(p)


def test_apparent_power_not_confused_with_real_power():
    """real_power and apparent_power are distinct fields (W vs VA)."""
    r = TelemetryReading.model_validate(VALID_PAYLOAD)
    assert r.real_power != r.apparent_power
    assert r.power_factor == pytest.approx(977.5 / 1002.24, abs=0.01)


def test_device_status_schema():
    s = DeviceStatus.model_validate({
        "device_id": "energy-node-001",
        "status": "online",
        "wifi": True,
        "mqtt": True,
    })
    assert s.status == "online"


def test_device_status_invalid_status():
    with pytest.raises(ValidationError):
        DeviceStatus.model_validate({
            "device_id": "x", "status": "exploded"})
