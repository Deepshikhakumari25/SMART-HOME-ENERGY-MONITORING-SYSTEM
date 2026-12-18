/** API client for the Smart Home Energy Monitoring backend.
 *
 * Base URL comes from VITE_API_URL (default: same origin, proxied by Vite
 * in dev). No secrets are ever stored or sent by this client.
 */

const BASE = (import.meta.env.VITE_API_URL as string | undefined) ?? "";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function get<T>(path: string): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    headers: { Accept: "application/json" },
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const body = await resp.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(resp.status, detail);
  }
  return (await resp.json()) as T;
}

// ---- types mirroring backend contracts ----

export interface DeviceInfo {
  device_id: string;
  device_name?: string | null;
  last_seen?: string | null;
  status?: string;
}

export interface LatestReading {
  reading: Record<string, unknown> | null;
}

export interface TimeseriesPoint {
  timestamp: string | null;
  voltage: number | null;
  current: number | null;
  real_power_w: number | null;
  apparent_power_va: number | null;
  power_factor: number | null;
  frequency_hz: number | null;
  energy_kwh: number | null;
  measurement_status?: string | null;
}

export interface TimeseriesResponse {
  device_id: string | null;
  count: number;
  points: TimeseriesPoint[];
}

export interface MlReadiness {
  data_source?: string;
  device_id: string | null;
  raw_readings: number;
  hourly_buckets: number;
  hours_missing: number;
  coverage_ratio: number;
  last_received_at: string | null;
  last_reading_at?: string | null;
  telemetry_age_seconds?: number | null;
  hours_remaining_baseline?: number;
  hours_remaining_model?: number;
  data_span_hours: number;
  sufficient_for_baseline: boolean;
  sufficient_for_model: number;
  ready_for_ml_model: boolean;
  notes: string[];
}

export interface ForecastPoint {
  timestamp: string;
  energy_kwh: number;
}

export interface ForecastResponse {
  status: "ok" | "insufficient_data";
  data_source?: string;
  model_used: string | null;
  horizon_hours: number;
  points: ForecastPoint[];
  metrics: Record<string, unknown> | null;
  required_hours: number;
  available_hours: number;
  notes: string[];
}

export interface AnomalyItem {
  type: string;
  severity: string;
  timestamp: string;
  observed: number | null;
  expected_range: (number | null)[];
  explanation: string;
  is_communication_issue: boolean;
}

export interface AnomalyListResponse {
  count: number;
  communication_issues: number;
  energy_anomalies: number;
  anomalies: AnomalyItem[];
  data_source?: string;
}

export interface InsightItem {
  type: string;
  severity: string;
  title: string;
  detail: string;
  data_basis?: string | null;
  potential_saving_kwh_per_period?: number | null;
  estimated_cost?: number | null;
  cost_note?: string | null;
}

export interface InsightsResponse {
  count: number;
  insights: InsightItem[];
  data_source?: string;
}

export interface ModelPerformance {
  available: boolean;
  model?: string | null;
  trained_at?: string | null;
  metrics?: Record<string, unknown> | null;
  artifact_path?: string | null;
  note?: string | null;
}

export const api = {
  health: () => get<{ status: string }>("/health"),
  devices: () => get<DeviceInfo[]>("/api/v1/devices"),
  latest: (deviceId?: string) =>
    get<LatestReading>(
      `/api/v1/energy/latest${deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  timeseries: (deviceId?: string, limit = 500) =>
    get<TimeseriesResponse>(
      `/api/v1/energy/timeseries?limit=${limit}${deviceId ? `&device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  mlReadiness: (deviceId?: string) =>
    get<MlReadiness>(
      `/api/v1/ml/readiness${deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  mlForecast: (deviceId?: string, horizon = 24) =>
    get<ForecastResponse>(
      `/api/v1/ml/forecast?horizon=${horizon}${deviceId ? `&device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  mlAnomalies: (deviceId?: string, hours = 168) =>
    get<AnomalyListResponse>(
      `/api/v1/ml/anomalies?hours=${hours}${deviceId ? `&device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  mlInsights: (deviceId?: string) =>
    get<InsightsResponse>(
      `/api/v1/ml/insights${deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : ""}`,
    ),
  mlModel: (deviceId = "all") =>
    get<ModelPerformance>(`/api/v1/ml/model?device_id=${encodeURIComponent(deviceId)}`),
  // --- isolated synthetic demo endpoints (never touch the real DB) ---
  mlDemoReadiness: () => get<MlReadiness>("/api/v1/ml/demo/readiness"),
  mlDemoForecast: (horizon = 24) =>
    get<ForecastResponse>(`/api/v1/ml/demo/forecast?horizon=${horizon}`),
  mlDemoAnomalies: (hours = 168) =>
    get<AnomalyListResponse>(`/api/v1/ml/demo/anomalies?hours=${hours}`),
  mlDemoInsights: () => get<InsightsResponse>("/api/v1/ml/demo/insights"),
  mlDemoModel: () => get<ModelPerformance>("/api/v1/ml/demo/model"),
};
