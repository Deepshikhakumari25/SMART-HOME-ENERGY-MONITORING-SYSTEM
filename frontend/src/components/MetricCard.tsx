export function MetricCard({
  label,
  value,
  unit,
  decimals = 1,
  status,
}: {
  label: string;
  value: number | null | undefined;
  unit: string;
  decimals?: number;
  status?: "ok" | "degraded" | "offline";
}) {
  const unavailable = value === null || value === undefined || Number.isNaN(value);
  return (
    <div className={`metric-card ${status ?? ""}`} role="group" aria-label={label}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">
        {unavailable ? (
          <span className="metric-unavailable" title="No telemetry received">
            —
          </span>
        ) : (
          <>
            {value!.toFixed(decimals)}
            <span className="metric-unit"> {unit}</span>
          </>
        )}
      </div>
      <div className="metric-status">
        {unavailable ? "no data" : status === "degraded" ? "degraded" : "live"}
      </div>
    </div>
  );
}
