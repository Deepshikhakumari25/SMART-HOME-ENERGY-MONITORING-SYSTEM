"""Pydantic schemas for the versioned telemetry contract.

Contract reference: docs/TELEMETRY_SCHEMA.md
Units:
  voltage        - volts (V)
  current        - amps (A)
  real_power     - watts (W)  -- active power, NOT apparent power
  apparent_power - volt-amps (VA)
  power_factor   - dimensionless
  frequency      - hertz (Hz)
  energy_kwh     - kilowatt-hours (kWh), cumulative imported energy
"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

SCHEMA_VERSION = "1.0"


class TelemetryReading(BaseModel):
    """Payload published on home/energy/v1/main."""

    schema_version: str = Field(default=SCHEMA_VERSION, pattern=r"^\d+\.\d+$")
    device_id: str = Field(min_length=1, max_length=64)
    device_name: Optional[str] = Field(default=None, max_length=128)
    firmware_version: Optional[str] = Field(default=None, max_length=32)
    meter_driver: Optional[str] = Field(default=None, max_length=32)

    timestamp: Optional[datetime] = None
    time_source: Optional[str] = Field(default=None, pattern=r"^(ntp|uptime)$")
    uptime_ms: Optional[int] = Field(default=None, ge=0)

    wifi: Optional[bool] = None
    measurement_status: str = Field(default="ok", pattern=r"^(ok|degraded)$")
    consecutive_errors: Optional[int] = Field(default=None, ge=0)

    # Measurements - all optional because degraded payloads omit fields
    # rather than publishing fabricated values.
    voltage: Optional[float] = Field(default=None, ge=0.0, le=400.0)
    current: Optional[float] = Field(default=None, ge=-500.0, le=500.0)
    real_power: Optional[float] = Field(default=None, ge=-100000.0, le=1000000.0)
    apparent_power: Optional[float] = Field(default=None, ge=0.0, le=1000000.0)
    power_factor: Optional[float] = Field(default=None, ge=-1.5, le=1.5)
    frequency: Optional[float] = Field(default=None, ge=0.0, le=100.0)
    energy_kwh: Optional[float] = Field(default=None, ge=0.0, le=10000000.0)

    model_config = {"extra": "allow"}


class DeviceStatus(BaseModel):
    """Payload published (retained) on the device status topic."""

    schema_version: str = Field(default=SCHEMA_VERSION, pattern=r"^\d+\.\d+$")
    device_id: str = Field(min_length=1, max_length=64)
    device_name: Optional[str] = None
    firmware_version: Optional[str] = None
    status: str = Field(pattern=r"^(online|degraded|offline)$")
    wifi: Optional[bool] = None
    mqtt: Optional[bool] = None
    meter_errors: Optional[int] = Field(default=None, ge=0)
    meter_error: Optional[str] = None
    timestamp: Optional[datetime] = None
    time_source: Optional[str] = Field(default=None, pattern=r"^(ntp|uptime)$")

    model_config = {"extra": "allow"}


class DeviceInfo(BaseModel):
    device_id: str
    device_name: Optional[str] = None
    last_seen: Optional[datetime] = None
    status: str = "unknown"


class EnergySummary(BaseModel):
    device_id: str
    sample_count: int
    window_start: Optional[datetime] = None
    window_end: Optional[datetime] = None
    avg_voltage: Optional[float] = None
    avg_current: Optional[float] = None
    avg_real_power_w: Optional[float] = None
    avg_apparent_power_va: Optional[float] = None
    avg_power_factor: Optional[float] = None
    avg_frequency_hz: Optional[float] = None
    energy_delta_kwh: Optional[float] = None  # cumulative - NOT interval energy
