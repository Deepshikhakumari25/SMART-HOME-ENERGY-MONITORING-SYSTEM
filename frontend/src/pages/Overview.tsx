import { useMemo, useState } from "react";
import { api, type DeviceInfo, type TimeseriesPoint } from "../api/client";
import { usePolling } from "../api/usePolling";
import { Card } from "../components/Card";
import { MetricCard } from "../components/MetricCard";
import { LineChart } from "../components/LineChart";
import { EmptyState, ErrorState, Loading } from "../components/States";

const RANGES = [
  { label: "1h", limit: 120 },
  { label: "6h", limit: 400 },
  { label: "24h", limit: 1500 },
  { label: "All", limit: 5000 },
] as const;

function num(v: unknown): number | null {
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

export default function Overview() {
  const [deviceId, setDeviceId] = useState<string>("");
  const [rangeIdx, setRangeIdx] = useState(1);

  const devices = usePolling<DeviceInfo[]>(() => api.devices(), 30000);
  const devId = deviceId || undefined;

  const latest = usePolling(() => api.latest(devId), 10000, [devId]);
  const series = usePolling(
    () => api.timeseries(devId, RANGES[rangeIdx].limit),
    15000,
    [devId, rangeIdx],
  );

  const reading = latest.data?.reading ?? null;
  const deviceStatus = useMemo(() => {
    if (!devId) return undefined;
    return devices.data?.find((d) => d.device_id === devId)?.status;
  }, [devices.data, devId]);

  const powerPoints = (series.data?.points ?? []).map((p: TimeseriesPoint) => ({
    x: p.timestamp ? new Date(p.timestamp).getTime() : 0,
    y: num(p.real_power_w),
  }));
  const energyPoints = (series.data?.points ?? []).map((p: TimeseriesPoint) => ({
    x: p.timestamp ? new Date(p.timestamp).getTime() : 0,
    y: num(p.energy_kwh),
  }));

  // honest window label: what time range the chart actually covers
  const pts = series.data?.points ?? [];
  const firstTs = pts.length ? pts[0].timestamp : null;
  const lastTs = pts.length ? pts[pts.length - 1].timestamp : null;
  const windowLabel =
    firstTs && lastTs
      ? `${new Date(firstTs).toLocaleString()} → ${new Date(
          lastTs,
        ).toLocaleString()} (${pts.length} readings)`
      : null;

  return (
    <div className="page">
      <div className="toolbar">
        <label>
          Device{" "}
          <select value={deviceId} onChange={(e) => setDeviceId(e.target.value)}>
            <option value="">All devices</option>
            {(devices.data ?? []).map((d) => (
              <option key={d.device_id} value={d.device_id}>
                {d.device_name || d.device_id}
              </option>
            ))}
          </select>
        </label>
        <label>
          Range{" "}
          <select
            value={rangeIdx}
            onChange={(e) => setRangeIdx(Number(e.target.value))}
          >
            {RANGES.map((r, i) => (
              <option key={r.label} value={i}>
                {r.label}
              </option>
            ))}
          </select>
        </label>
        {latest.refreshedAt && (
          <span className="muted">
            updated {latest.refreshedAt.toLocaleTimeString()}
          </span>
        )}
      </div>

      {latest.loading ? (
        <Loading />
      ) : latest.error ? (
        <ErrorState message={latest.error} onRetry={latest.refresh} />
      ) : !reading ? (
        <EmptyState
          title="No telemetry yet"
          hint="Publish telemetry via MQTT (simulator or ESP32) to populate this dashboard. Nothing is shown until real data arrives."
        />
      ) : (
        <>
          <div className="metric-grid">
            <MetricCard label="Voltage" value={num(reading.voltage)} unit="V" decimals={1} status={deviceStatus as never} />
            <MetricCard label="Current" value={num(reading.current)} unit="A" decimals={2} />
            <MetricCard label="Real Power" value={num(reading.real_power_w ?? reading.real_power)} unit="W" decimals={1} />
            <MetricCard label="Power Factor" value={num(reading.power_factor)} unit="" decimals={3} />
            <MetricCard label="Frequency" value={num(reading.frequency_hz ?? reading.frequency)} unit="Hz" decimals={2} />
            <MetricCard label="Energy (cumulative)" value={num(reading.energy_kwh)} unit="kWh" decimals={3} />
          </div>

          <div className="chart-grid">
            <Card title="Real power" subtitle="W — active power">
              {windowLabel && <div className="chart-window">{windowLabel}</div>}
              {series.loading ? (
                <Loading label="Loading history…" />
              ) : series.error ? (
                <ErrorState message={series.error} onRetry={series.refresh} />
              ) : (
                <LineChart points={powerPoints} unit="W" formatY={(v) => v.toFixed(0)} />
              )}
            </Card>
            <Card title="Cumulative energy" subtitle="kWh — meter register (not interval use)">
              {windowLabel && <div className="chart-window">{windowLabel}</div>}
              {series.loading ? (
                <Loading label="Loading history…" />
              ) : series.error ? (
                <ErrorState message={series.error} onRetry={series.refresh} />
              ) : (
                <LineChart points={energyPoints} unit="kWh" formatY={(v) => v.toFixed(2)} />
              )}
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
