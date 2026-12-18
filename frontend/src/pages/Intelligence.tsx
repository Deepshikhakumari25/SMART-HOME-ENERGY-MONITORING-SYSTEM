import { api } from "../api/client";
import { usePolling } from "../api/usePolling";
import { Card } from "../components/Card";
import { LineChart } from "../components/LineChart";
import { EmptyState, ErrorState, Loading } from "../components/States";

export default function Intelligence() {
  const readiness = usePolling(() => api.mlReadiness(), 30000);
  const forecast = usePolling(() => api.mlForecast(), 60000);
  const anomalies = usePolling(() => api.mlAnomalies(), 60000);
  const insights = usePolling(() => api.mlInsights(), 60000);
  const model = usePolling(() => api.mlModel(), 120000);

  const r = readiness.data;
  const f = forecast.data;

  return (
    <div className="page">
      {/* Readiness indicator */}
      <Card title="Model readiness" subtitle="historical data requirement">
        {readiness.loading ? (
          <Loading />
        ) : readiness.error ? (
          <ErrorState message={readiness.error} onRetry={readiness.refresh} />
        ) : r ? (
          <div className="readiness">
            <div className={`badge ${r.ready_for_ml_model ? "badge-ok" : "badge-warn"}`}>
              {r.ready_for_ml_model ? "Ready for ML model" : "Insufficient history"}
            </div>
            <dl className="kv">
              <dt>Hourly buckets</dt><dd>{r.hourly_buckets}</dd>
              <dt>Data span</dt><dd>{r.data_span_hours.toFixed(1)} h</dd>
              <dt>Missing hours</dt><dd>{r.hours_missing}</dd>
              <dt>Coverage</dt><dd>{(r.coverage_ratio * 100).toFixed(0)}%</dd>
              <dt>Required for ML</dt><dd>{r.sufficient_for_model} h</dd>
            </dl>
            {!r.ready_for_ml_model && (
              <p className="muted">
                Need ≥ {r.sufficient_for_model} hourly buckets (≈14 days of
                continuous telemetry) before the ML forecaster is used. A
                seasonal-naive baseline kicks in at ≥48 h. Currently{" "}
                {r.hourly_buckets} — keep collecting real telemetry.
              </p>
            )}
            {r.notes.map((n, i) => (
              <p key={i} className="muted">{n}</p>
            ))}
          </div>
        ) : null}
      </Card>

      {/* Forecast */}
      <Card title="24-hour forecast" subtitle="kWh per hour — model output only">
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
              model: {f.model_used ?? "—"} · horizon {f.horizon_hours} h
              {f.metrics ? " · metrics on held-out test split only" : ""}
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
                <tr><th>Time</th><th>Type</th><th>Observed</th><th>Expected</th></tr>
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
            <dl className="kv">
              <dt>Model</dt><dd>{model.data.model ?? "—"}</dd>
              <dt>Trained</dt><dd>{model.data.trained_at ?? "—"}</dd>
              <dt>Test MAE</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.mae)} kWh</dd>
              <dt>Test RMSE</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.rmse)} kWh</dd>
              <dt>Test R²</dt><dd>{fmtMetric((model.data.metrics as any)?.test?.r2)}</dd>
              <dt>Test n</dt><dd>{String((model.data.metrics as any)?.test?.n ?? "—")}</dd>
            </dl>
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
