/** Dependency-free SVG time-series chart.
 * Renders gaps as gaps (no interpolation across missing points) and an
 * honest empty state when there is nothing to show. */

export interface SeriesPoint {
  x: number; // epoch ms or index
  y: number | null;
}

export function LineChart({
  points,
  height = 180,
  unit = "",
  formatY = (v: number) => v.toFixed(1),
  emptyMessage = "No data in the selected range",
}: {
  points: SeriesPoint[];
  height?: number;
  unit?: string;
  formatY?: (v: number) => string;
  emptyMessage?: string;
}) {
  const valid = points.filter((p) => p.y !== null && Number.isFinite(p.y));
  if (valid.length === 0) {
    return (
      <div className="chart-empty" style={{ height }}>
        {emptyMessage}
      </div>
    );
  }

  const W = 600;
  const H = height;
  const PAD = 8;
  const xs = points.map((p) => p.x);
  const ys = valid.map((p) => p.y as number);
  const xMin = Math.min(...xs);
  const xMax = Math.max(...xs);
  const yMin = Math.min(...ys);
  const yMax = Math.max(...ys);
  const yPad = (yMax - yMin) * 0.08 || 1;

  const sx = (x: number) =>
    xMax === xMin ? W / 2 : PAD + ((x - xMin) / (xMax - xMin)) * (W - 2 * PAD);
  const sy = (y: number) =>
    H - PAD - ((y - (yMin - yPad)) / (yMax - yMin + 2 * yPad)) * (H - 2 * PAD);

  // split into contiguous runs so gaps render as gaps
  const runs: SeriesPoint[][] = [];
  let current: SeriesPoint[] = [];
  for (const p of points) {
    if (p.y === null || !Number.isFinite(p.y)) {
      if (current.length) runs.push(current);
      current = [];
    } else {
      current.push(p);
    }
  }
  if (current.length) runs.push(current);

  const path = (run: SeriesPoint[]) =>
    run
      .map((p, i) => `${i === 0 ? "M" : "L"}${sx(p.x).toFixed(1)},${sy(p.y as number).toFixed(1)}`)
      .join(" ");

  return (
    <div className="line-chart" role="img" aria-label={`chart ${unit}`}>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" width="100%" height={H}>
        {runs.map((r, i) => (
          <path key={i} d={path(r)} fill="none" stroke="var(--accent)" strokeWidth="1.5" />
        ))}
        {/* y-axis min/max labels */}
        <text x={4} y={12} className="chart-tick">{formatY(yMax)}</text>
        <text x={4} y={H - 4} className="chart-tick">{formatY(yMin)}</text>
      </svg>
      {unit && <div className="chart-unit">{unit}</div>}
    </div>
  );
}
