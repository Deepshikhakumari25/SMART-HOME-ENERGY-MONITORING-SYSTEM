"""Pydantic schemas for ML / energy-intelligence API responses (Phase 3)."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class ForecastPoint(BaseModel):
    timestamp: str
    energy_kwh: float = Field(description="Forecast hourly energy, kWh")


class ForecastResponse(BaseModel):
    status: str = Field(description="'ok' or 'insufficient_data'")
    model_used: Optional[str] = None
    horizon_hours: int
    points: list[ForecastPoint] = []
    metrics: Optional[dict] = None
    required_hours: int
    available_hours: int
    data_source: str = "live"
    notes: list[str] = []


class AnomalyItem(BaseModel):
    type: str
    severity: str
    timestamp: str
    observed: Optional[float] = None
    expected_range: list[Optional[float]]
    explanation: str
    is_communication_issue: bool = False
    data_source: Optional[str] = None


class AnomalyListResponse(BaseModel):
    count: int
    communication_issues: int
    energy_anomalies: int
    anomalies: list[AnomalyItem]
    data_source: Optional[str] = None


class InsightItem(BaseModel):
    type: str
    severity: str
    title: str
    detail: str
    data_basis: Optional[str] = None
    potential_saving_kwh_per_period: Optional[float] = None
    estimated_cost: Optional[float] = None
    cost_note: Optional[str] = None
    data_source: Optional[str] = None


class InsightsResponse(BaseModel):
    count: int
    insights: list[InsightItem]
    data_source: Optional[str] = None


class ModelPerformance(BaseModel):
    available: bool
    model: Optional[str] = None
    trained_at: Optional[str] = None
    metrics: Optional[dict] = None
    artifact_path: Optional[str] = None
    note: Optional[str] = None


class ReadinessResponse(BaseModel):
    device_id: Optional[str] = None
    raw_readings: int
    hourly_buckets: int
    hours_missing: int
    coverage_ratio: float
    last_received_at: Optional[str] = None
    last_reading_at: Optional[str] = None
    telemetry_age_seconds: Optional[float] = None
    hours_remaining_baseline: int = 0
    hours_remaining_model: int = 0
    data_span_hours: float
    sufficient_for_baseline: bool
    sufficient_for_model: int  # hours required
    ready_for_ml_model: bool
    notes: list[str] = []
