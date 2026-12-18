/** Dependency-free SVG time-series chart.
 * - gaps render as gaps (no interpolation, no zero-fill)
 * - nice-number Y axis with unit-aware ticks
 * - time labels on X axis (first / middle / last)
 * - hover tooltip showing nearest point's value + timestamp
 * - dots rendered when the series is sparse
 * - honest empty state when there is nothing to show
 */

import { useRef } from "react";
import type { MouseEvent } from "react";

export interface SeriesPoint {
  x: number; // epoch ms
  y: number | null;
  label?: string; // optional pre-formatted x label
}

function niceTicks(min: number, max: number, count = 4): number[] {
  if (!Number.isFinite(min) || !Number.isFinite(max) || max === min) {
    return [min];
  }
  const span = max - min;
  const step0 = span / count;
  const mag = Math.pow(10, Math.floor(Math.log10(step0)));
  const norm = step0 / mag;
  const step = (norm >= 5 ? 10 : norm >= 2 ? 5 : norm >= 1 ? 2 : 1) * mag;
  const start = Math.ceil(min / step) * step;
  const ticks: number[] = [];
  for (let v = start; v <= max + step * 0.5; v += step) ticks.push(v);
  return ticks;
}

function fmtTime(ms: number): string {
  const d = new Date(ms);
  return d.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function LineChart({
  points,
  height = 200,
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

  const W = 640;
  const H = height;
  const PAD_L = 46;
  const PAD_R = 10;
  const PAD_T = 10;
  const PAD_B = 22;

  const xs = points.map((p) => p.x);
  const ys = valid.map((p) => p.y as number);
  const xMin = Math.min(...xs);
  const xMax = Math.max(...xs);
  const yMin = Math.min(...ys);
  const yMax = Math.max(...ys);
  const yPad = (yMax - yMin) * 0.1 || Math.abs(yMax) * 0.05 || 1;
  const lo = yMin - yPad;
  const hi = yMax + yPad;

  const sx = (x: number) =>
    xMax === xMin
      ? (PAD_L + W - PAD_R) / 2
      : PAD_L + ((x - xMin) / (xMax - xMin)) * (W - PAD_L - PAD_R);
  const sy = (y: number) =>
    H - PAD_B - ((y - lo) / (hi - lo)) * (H - PAD_T - PAD_B);

  // contiguous runs so gaps render as gaps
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
      .map(
        (p, i) =>
          `${i === 0 ? "M" : "L"}${sx(p.x).toFixed(1)},${sy(p.y as number).toFixed(1)}`,
      )
      .join(" ");

  const ticks = niceTicks(lo, hi, 4);
  const sparse = valid.length < 60;
  const midX = points[Math.floor(points.length / 2)];

  const tipRef = useRef<HTMLDivElement>(null);

  // hover: nearest valid point
  const onMove = (e: MouseEvent<SVGSVGElement>) => {
    const rect = (e.currentTarget as SVGSVGElement).getBoundingClientRect();
    const frac = (e.clientX - rect.left) / rect.width;
    const targetX = xMin + frac * (xMax - xMin);
    let best: SeriesPoint | null = null;
    let bestD = Infinity;
    for (const p of valid) {
      const d = Math.abs(p.x - targetX);
      if (d < bestD) {
        bestD = d;
        best = p;
      }
    }
    const tip = tipRef.current;
    if (tip && best) {
      tip.style.display = "block";
      tip.style.left = `${Math.min(92, Math.max(8, frac * 100))}%`;
      tip.textContent = `${fmtTime(best.x)} — ${formatY(best.y as number)} ${unit}`;
    }
  };
  const onLeave = () => {
    if (tipRef.current) tipRef.current.style.display = "none";
  };

  return (
    <div className="line-chart" role="img" aria-label={`chart ${unit}`}>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        width="100%"
        height={H}
        onMouseMove={onMove}
        onMouseLeave={onLeave}
      >
        {/* horizontal gridlines + y ticks */}
        {ticks.map((t, i) => (
          <g key={i}>
            <line
              x1={PAD_L}
              x2={W - PAD_R}
              y1={sy(t)}
              y2={sy(t)}
              stroke="var(--border)"
              strokeWidth="0.5"
            />
            <text x={PAD_L - 6} y={sy(t) + 3} textAnchor="end" className="chart-tick">
              {formatY(t)}
            </text>
          </g>
        ))}
        {/* x labels: first / middle / last */}
        <text x={PAD_L} y={H - 6} className="chart-tick">{fmtTime(xMin)}</text>
        {midX && (
          <text x={sx(midX.x)} y={H - 6} textAnchor="middle" className="chart-tick">
            {fmtTime(midX.x)}
          </text>
        )}
        <text x={W - PAD_R} y={H - 6} textAnchor="end" className="chart-tick">
          {fmtTime(xMax)}
        </text>
        {/* series */}
        {runs.map((r, i) => (
          <path
            key={i}
            d={path(r)}
            fill="none"
            stroke="var(--accent)"
            strokeWidth="1.5"
            vectorEffect="non-scaling-stroke"
          />
        ))}
        {sparse &&
          valid.map((p, i) => (
            <circle key={i} cx={sx(p.x)} cy={sy(p.y as number)} r="2.5" fill="var(--accent)" />
          ))}
        <rect x={0} y={0} width={W} height={H} fill="transparent" />
      </svg>
      <div ref={tipRef} className="chart-tooltip" style={{ display: "none" }} />
      {unit && <div className="chart-unit">{unit}</div>}
    </div>
  );
}
