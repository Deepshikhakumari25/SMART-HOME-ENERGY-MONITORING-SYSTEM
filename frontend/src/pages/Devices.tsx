import { api, type DeviceInfo } from "../api/client";
import { usePolling } from "../api/usePolling";
import { Card } from "../components/Card";
import { EmptyState, ErrorState, Loading } from "../components/States";

function ago(iso?: string | null): string {
  if (!iso) return "never";
  const t = new Date(iso).getTime();
  if (Number.isNaN(t)) return "unknown";
  const s = Math.max(0, Math.floor((Date.now() - t) / 1000));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`;
  return `${Math.floor(s / 86400)}d ago`;
}

export default function Devices() {
  const devices = usePolling<DeviceInfo[]>(() => api.devices(), 15000);
  const health = usePolling(() => api.health(), 15000);

  return (
    <div className="page">
      <Card title="Backend health" subtitle="/health endpoint">
        {health.loading ? (
          <Loading />
        ) : health.error ? (
          <ErrorState message={health.error} onRetry={health.refresh} />
        ) : (
          <div className="health-row">
            <span className={`badge ${health.data?.status === "ok" ? "badge-ok" : "badge-warn"}`}>
              {health.data?.status ?? "unknown"}
            </span>
            <span className="muted">FastAPI backend reachable</span>
          </div>
        )}
      </Card>

      <Card title="Devices" subtitle="MQTT status + last seen">
        {devices.loading ? (
          <Loading />
        ) : devices.error ? (
          <ErrorState message={devices.error} onRetry={devices.refresh} />
        ) : !devices.data || devices.data.length === 0 ? (
          <EmptyState title="No devices registered" hint="Devices appear after their first status/telemetry message." />
        ) : (
          <table className="table">
            <thead>
              <tr><th>Device</th><th>Status</th><th>Last seen</th></tr>
            </thead>
            <tbody>
              {devices.data.map((d) => (
                <tr key={d.device_id}>
                  <td>
                    <strong>{d.device_name || d.device_id}</strong>
                    <div className="muted">{d.device_id}</div>
                  </td>
                  <td>
                    <span className={`badge ${d.status === "online" ? "badge-ok" : d.status === "offline" ? "badge-err" : "badge-warn"}`}>
                      {d.status ?? "unknown"}
                    </span>
                  </td>
                  <td>{ago(d.last_seen)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Card>

      <Card title="Infrastructure" subtitle="what this dashboard can see">
        <ul className="insights">
          <li className="insight sev-info">
            <strong>Telemetry path</strong>
            <p>ESP32/simulator → MQTT (Mosquitto) → backend → SQLite. Telegraf → InfluxDB → Grafana is the parallel time-series path.</p>
          </li>
          <li className="insight sev-info">
            <strong>Data honesty</strong>
            <p>Empty panels mean no data was received — never zero consumption. Simulator data is labelled by meter_driver="simulator".</p>
          </li>
        </ul>
      </Card>
    </div>
  );
}
