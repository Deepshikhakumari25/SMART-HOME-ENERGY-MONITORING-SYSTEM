import { useState } from "react";
import { api, type MlReadiness } from "../api/client";
import { usePolling } from "../api/usePolling";
import { Card } from "../components/Card";
import { LineChart } from "../components/LineChart";
import { EmptyState, ErrorState, Loading } from "../components/States";

function ProgressBar({
  label, have, need, remaining,
}: { label: string; have: number; need: number; remaining?: number }) {
  const pct = Math.min(100, Math.round((have / need) * 100));
  const done = have >= need;
  return (
    <div className="progress-row">
      <div className="progress-label">
        <span>{label}</span>
        <span className="muted">
          {have}/{need} h{done ? " ✓" : remaining != null ? ` · ${remaining} h remaining` : ""}
        </span>
      </div>
      <div className="progress-track">
        <div
          className={`progress-fill ${done ? "done" : ""}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function ReadinessCard({ r, demo }: { r: MlReadiness; demo: boolean }) {
  return (
    <div className="readiness">
      <div className={`badge ${r.ready_for_ml_model ? "badge-ok" : "badge-warn"}`}>
        {r.ready_for_ml_model ? "Ready for ML model" : "Insufficient history"}
      </div>
      <ProgressBar label="Forecast baseline" have={r.hourly_buckets} need={48}
        remaining={r.hours_remaining_baseline} />
      <ProgressBar label="Recommendations" have={r.hourly_buckets} need={24}
        remaining={Math.max(0, 24 - r.hourly_buckets)} />
      <ProgressBar
        label="Advanced ML model"
        have={r.hourly_buckets}
        need={r.sufficient_for_model}
        remaining={r.hours_remaining_model}
      />
      <dl className="kv">
        <dt>Hourly buckets</dt><dd>{r.hourly_buckets}</dd>
        <dt>Data span</dt><dd>{r.data_span_hours.toFixed(1)} h</dd>
        <dt>Missing hours</dt><dd>{r.hours_missing}</dd>
        <dt>Coverage</dt><dd>{(r.coverage_ratio * 100).toFixed(0)}%</dd>
        <dt>Last telemetry</dt>
        <dd>
          {r.last_reading_at
            ? `${new Date(r.last_reading_at).toLocaleString()}${
                r.telemetry_age_seconds != null
                  ? ` (${Math.round(r.telemetry_age_seconds)}s ago)`
                  : ""
              }`
            : r.data_source === "synthetic_demo"
              ? "n/a (synthetic series)"
              : "never"}
        </dd>
      </dl>
      {!r.ready_for_ml_model && (
        <p className="muted">
          Need ≥ {r.sufficient_for_model} hourly buckets (≈14 days of
          continuous telemetry) before the ML forecaster is used. A
          seasonal-naive baseline kicks in at ≥48 h. Currently{" "}
          {r.hourly_buckets}.
        </p>
      )}
      {r.notes.map((n, i) => (
        <p key={i} className="muted">{n}</p>
      ))}
      {demo && (
        <p className="demo-tag">SYNTHETIC DEMONSTRATION DATA — not real telemetry</p>
      )}
    </div>
  );
}

export default function Intelligence() {
  const [demo, setDemo] = useState(false);

  const readiness = usePolling(
    () => (demo ? api.mlDemoReadiness() : api.mlReadiness()),
    30000,
    [demo],
  );
  const forecast = usePolling(
    () => (demo ? api.mlDemoForecast() : api.mlForecast()),
    60000,
    [demo],
  );
  const anomalies = usePolling(
    () => (demo ? api.mlDemoAnomalies() : api.mlAnomalies()),
    60000,
    [demo],
  );
  const insights = usePolling(
    () => (demo ? api.mlDemoInsights() : api.mlInsights()),
    60000,
    [demo],
  );
  const model = usePolling(
    () => (demo ? api.mlDemoModel() : api.mlModel()),
    120000,
    [demo],
  );

  const r = readiness.data;
  const f = forecast.data;
  const isDemo = demo || f?.data_source === "synthetic_demo" ||
    anomalies.data?.data_source === "synthetic_demo";

  return (
    <div className="page">
      <div className="toolbar">
        <div className="mode-switch" role="group" aria-label="data mode">
          <button
            className={`btn ${!demo ? "btn-active" : ""}`}
            onClick={() => setDemo(false)}
          >
            Live data
          </button>
          <button
            className={`btn ${demo ? "btn-active" : ""}`}
            onClick={() => setDemo(true)}
          >
            Demo mode (synthetic)
          </button>
        </div>
        {isDemo && (
          <span className="demo-tag">
            SYNTHETIC DEMONSTRATION DATA — isolated dataset, not real telemetry
          </span>
        )}
      </div>

      {/* Readiness indicator */}
      <Card title="Model readiness" subtitle="historical data requirement">
        {readiness.loading ? (
          <Loading />
        ) : readiness.error ? (
          <ErrorState message={readiness.error} onRetry={readiness.refresh} />
        ) : r ? (
          <ReadinessCard r={r} demo={isDemo} />
        ) : null}
      </Card>

      {/* Forecast */}
      <Card
        title="24-hour forecast"
        subtitle={
          f?.model_used
            ? `model: ${f.model_used} · horizon ${f.horizon_hours} h`
            : "kWh per hour — model output only"
        }
      >
        {forecast.loading ? (
          <Loading />
        ) : forecast.error ? (
          <ErrorState message={forecast.error} onRetry={forecast.refresh} />
        ) : f?.status === "insufficient_data" ? (
          <EmptyState
            title="Forecast unavailable"
            hint={f.notes[0] ?? "Insufficient historical data."}
          />
        ) : f && f.points.length > 0 ? (
          <>
            <LineChart
              points={f.points.map((p) => ({
                x: new Date(p.timestamp).getTime(),
                y: p.energy_kwh,
              }))}
              unit="kWh/h"
              formatY={(v) => v.toFixed(2)}
            />
            <p className="muted">
              status: {f.status} · model: {f.model_used ?? "—"} · horizon{" "}
              {f.horizon_hours} h
              {f.metrics ? " · metrics on held-out test split only" : ""}
              {isDemo ? " · SYNTHETIC — not real-world accuracy" : ""}
            </p>
            {f.notes.map((n, i) => (
              <p key={i} className="muted">{n}</p>
            ))}
          </>
        ) : (
          <EmptyState title="No forecast" hint="Run after readiness threshold is met." />
        )}
      </Card>

      <div className="chart-grid">
        {/* Anomalies */}
        <Card title="Anomalies" subtitle="statistical detectors">
          {anomalies.loading ? (
            <Loading />
          ) : anomalies.error ? (
            <ErrorState message={anomalies.error} onRetry={anomalies.refresh} />
          ) : anomalies.data && anomalies.data.anomalies.length > 0 ? (
            <table className="table">
              <thead>
                <tr><th>Time</th><th>Type</th><th>Severity</th><th>Observed</th><th>Expected</th></tr>
              </thead>
              <tbody>
                {anomalies.data.anomalies.slice(0, 20).map((a, i) => (
                  <tr key={i} className={a.is_communication_issue ? "row-comm" : ""}>
                    <td>{new Date(a.timestamp).toLocaleString()}</td>
                    <td>
                      {a.type}
                      {a.is_communication_issue && (
                        <span className="badge badge-comm"> comms</span>
                      )}
                    </td>
                    <td>
                      <span className={`badge ${a.severity === "critical" ? "badge-err" : a.severity === "warning" ? "badge-warn" : "badge-ok"}`}>
                        {a.severity}
                      </span>
                    </td>
                    <td>{a.observed ?? "—"}</td>
                    <td>
                      {a.expected_range[0] ?? "—"} – {a.expected_range[1] ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <EmptyState title="No anomalies" hint="Statistical fences found nothing unusual in the window." />
          )}
        </Card>

        {/* Insights */}
        <Card title="Recommendations" subtitle="rule-based insights">
          {insights.loading ? (
            <Loading />
          ) : insights.error ? (
            <ErrorState message={insights.error} onRetry={insights.refresh} />
          ) : insights.data && insights.data.insights.length > 0 ? (
            <ul className="insights">
              {insights.data.insights.map((i, k) => (
                <li key={k} className={`insight sev-${i.severity}`}>
                  <strong>{i.title}</strong>
                  {i.severity && (
                    <span className={`badge ${i.severity === "warning" ? "badge-warn" : "badge-ok"}`} style={{ marginLeft: 8 }}>
                      {i.severity}
                    </span>
                  )}
                  <p>{i.detail}</p>
                  {i.cost_note && <p className="muted">{i.cost_note}</p>}
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState title="No insights yet" hint="Needs at least ~24 hourly buckets of history." />
          )}
        </Card>
      </div>

      {/* Model performance */}
      <Card title="Model performance" subtitle="held-out chronological test split">
        {model.loading ? (
          <Loading />
        ) : model.error ? (
          <ErrorState message={model.error} onRetry={model.refresh} />
        ) : model.data ? (
          model.data.available && model.data.metrics ? (
            <>
              <dl className="kv">
                <dt>Model</dt><dd>{model.data.model ?? "—"}</dd>
                <dt>Training status</dt>
                <dd>{model.data.trained_at ? "trained" : "not trained"}</dd>
                <dt>Test MAE</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.mae)} kWh</dd>
                <dt>Test RMSE</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.rmse)} kWh</dd>
                <dt>Test R²</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.r2)}</dd>
                <dt>Test n</dt><dd>{String((model.data.metrics as any)?.test?.n ?? "—")}</dd>
              </dl>
              {isDemo && (
                <p className="demo-tag">
                  SYNTHETIC DEMO METRICS — describes the generator only,
                  NOT real-world accuracy.
                </p>
              )}
            </>
          ) : (
            <EmptyState title="No trained model" hint={model.data.note ?? "Insufficient data."} />
          )
        ) : null}
      </Card>
    </div>
  );
}

function fmtMetric(v: unknown): string {
  return typeof v === "number" && Number.isFinite(v) ? v.toFixed(4) : "—";
}
