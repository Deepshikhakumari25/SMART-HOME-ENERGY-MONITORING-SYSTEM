import { useState } from "react";
import Overview from "./pages/Overview";
import Intelligence from "./pages/Intelligence";
import Devices from "./pages/Devices";
import { api } from "./api/client";
import { usePolling } from "./api/usePolling";

type Page = "overview" | "intelligence" | "devices";

const NAV: { id: Page; label: string }[] = [
  { id: "overview", label: "Energy Overview" },
  { id: "intelligence", label: "AI Intelligence" },
  { id: "devices", label: "Devices & System" },
];

function initialPage(): Page {
  const h = window.location.hash.replace(/^#\/?/, "");
  return NAV.some((n) => n.id === h) ? (h as Page) : "overview";
}

export default function App() {
  const [page, setPage] = useState<Page>(initialPage);
  const health = usePolling(() => api.health(), 15000);
  const online = health.data?.status === "ok";

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <span className="brand-mark">⚡</span>
          <div>
            <div className="brand-title">Energy Monitor</div>
            <div className="brand-sub">Smart Home · v1</div>
          </div>
        </div>
        <nav>
          {NAV.map((n) => (
            <button
              key={n.id}
              className={`nav-item ${page === n.id ? "active" : ""}`}
              onClick={() => {
                setPage(n.id);
                window.location.hash = n.id;
              }}
              aria-current={page === n.id ? "page" : undefined}
            >
              {n.label}
            </button>
          ))}
        </nav>
        <div className="sidebar-foot muted">
          Telemetry: MQTT → FastAPI → SQLite
          <br />
          Analytics: Telegraf → InfluxDB → Grafana
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <h1>{NAV.find((n) => n.id === page)?.label}</h1>
          <div className="conn-status" role="status">
            <span className={`dot ${online ? "dot-ok" : "dot-err"}`} />
            {health.loading ? "connecting…" : online ? "Backend online" : "Backend offline"}
          </div>
        </header>
        <main>
          {page === "overview" && <Overview />}
          {page === "intelligence" && <Intelligence />}
          {page === "devices" && <Devices />}
        </main>
      </div>
    </div>
  );
}
