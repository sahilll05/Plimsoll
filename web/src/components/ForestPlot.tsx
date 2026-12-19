import { useState } from "react";
import type { SliceResult } from "../types/plimsoll";

interface ForestPlotProps {
  slices: SliceResult[];
  onSelectSlice: (slice: SliceResult) => void;
}

const COLOR_MAP: Record<string, string> = {
  regression: "#FB7185",
  suspected: "#F5B942",
  improvement: "#2DD4BF",
  ok: "#38BDF8",
};

const LEGEND_ITEMS = [
  { key: "regression", label: "Regression" },
  { key: "suspected", label: "Suspected" },
  { key: "ok", label: "Within Limit" },
  { key: "improvement", label: "Improvement" },
] as const;

export function ForestPlot({ slices, onSelectSlice }: ForestPlotProps) {
  const [hoveredId, setHoveredId] = useState<string | null>(null);

  const plotted = slices
    .filter((s) => s.delta !== null && s.ci95 !== null)
    .slice(0, 15);

  if (plotted.length === 0) {
    return (
      <p className="text-sm text-[#9BB0C5] py-4">
        No numeric slice deltas available to plot.
      </p>
    );
  }

  const width = 820;
  const rowH = 30;
  const padL = 290;
  const padR = 54;
  const padT = 28;
  const height = padT + rowH * plotted.length + 38;
  const plotW = width - padL - padR;

  const allVals: number[] = [0];
  for (const s of plotted) {
    if (s.delta !== null) allVals.push(s.delta);
    if (s.ci95) allVals.push(s.ci95[0], s.ci95[1]);
  }
  const minV = Math.min(...allVals);
  const maxV = Math.max(...allVals);
  const span = Math.max(maxV - minV, 0.02);
  const minX = minV - 0.1 * span;
  const maxX = maxV + 0.1 * span;

  const xPos = (v: number) => padL + ((v - minX) / (maxX - minX)) * plotW;
  const zeroX = xPos(0);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-[11px] font-mono-tabular text-[#9BB0C5]">
        {LEGEND_ITEMS.map((item) => (
          <span key={item.key} className="inline-flex items-center gap-1.5">
            <span
              className="w-2.5 h-2.5 rounded-full"
              style={{ backgroundColor: COLOR_MAP[item.key] }}
              aria-hidden="true"
            />
            {item.label}
          </span>
        ))}
        <span className="ml-auto text-[#6E839B]">95% paired CI · click bar to inspect</span>
      </div>

      <div className="overflow-x-auto rounded-lg border border-[rgba(148,184,218,0.12)] bg-[#070B11] p-3">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          className="w-full min-w-[600px]"
          role="img"
          aria-label="Forest plot of slice metric deltas and 95% confidence intervals"
        >
          {/* Subtle vertical reference grid */}
          {[0.25, 0.5, 0.75].map((frac) => {
            const gx = padL + frac * plotW;
            return (
              <line
                key={frac}
                x1={gx}
                y1={padT - 8}
                x2={gx}
                y2={height - 28}
                stroke="rgba(148, 184, 218, 0.06)"
              />
            );
          })}

          {/* Zero reference line */}
          <line
            x1={zeroX}
            y1={padT - 10}
            x2={zeroX}
            y2={height - 28}
            stroke="rgba(148, 184, 218, 0.45)"
            strokeDasharray="4 4"
            strokeWidth={1.3}
          />

          {plotted.map((slc, idx) => {
            const cy = padT + idx * rowH + rowH / 2;
            const ci = slc.ci95 as [number, number];
            const delta = slc.delta as number;
            const x1 = xPos(ci[0]);
            const x2 = xPos(ci[1]);
            const xm = xPos(delta);
            const color = COLOR_MAP[slc.classification] ?? "#38BDF8";
            const isHovered = hoveredId === slc.id;
            const label =
              slc.definition.length > 36
                ? `${slc.definition.slice(0, 33)}…`
                : slc.definition;

            return (
              <g
                key={slc.id}
                className="cursor-pointer outline-none"
                tabIndex={0}
                role="button"
                aria-label={`Inspect slice ${slc.definition}, delta ${delta.toFixed(4)}`}
                onMouseEnter={() => setHoveredId(slc.id)}
                onMouseLeave={() => setHoveredId(null)}
                onFocus={() => setHoveredId(slc.id)}
                onBlur={() => setHoveredId(null)}
                onClick={() => onSelectSlice(slc)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectSlice(slc);
                  }
                }}
              >
                <title>
                  {slc.definition}: delta={delta.toFixed(4)} CI=[{ci[0].toFixed(4)},{" "}
                  {ci[1].toFixed(4)}] (n={slc.n})
                </title>
                <rect
                  x={4}
                  y={cy - rowH / 2 + 2}
                  width={width - 8}
                  height={rowH - 4}
                  rx="5"
                  fill={isHovered ? "rgba(56, 189, 248, 0.08)" : "transparent"}
                />
                <text
                  x={padL - 12}
                  y={cy + 4}
                  textAnchor="end"
                  fontSize={11}
                  fontFamily="JetBrains Mono, monospace"
                  fill={isHovered ? "#E9F0F6" : "#9BB0C5"}
                >
                  {label}
                </text>
                {/* CI whisker caps */}
                <line
                  x1={x1}
                  y1={cy - 4}
                  x2={x1}
                  y2={cy + 4}
                  stroke={color}
                  strokeOpacity={0.6}
                  strokeWidth={1.5}
                />
                <line
                  x1={x2}
                  y1={cy - 4}
                  x2={x2}
                  y2={cy + 4}
                  stroke={color}
                  strokeOpacity={0.6}
                  strokeWidth={1.5}
                />
                {/* CI bar */}
                <line
                  x1={x1}
                  y1={cy}
                  x2={x2}
                  y2={cy}
                  stroke={color}
                  strokeWidth={isHovered ? 3 : 2.2}
                />
                {/* Point estimate */}
                <circle
                  cx={xm}
                  cy={cy}
                  r={isHovered ? 5.5 : 4.2}
                  fill="#070B11"
                  stroke={color}
                  strokeWidth={2.2}
                />
                {/* Delta readout */}
                <text
                  x={width - 10}
                  y={cy + 4}
                  textAnchor="end"
                  fontSize={10}
                  fontFamily="JetBrains Mono, monospace"
                  fill={delta < 0 ? "#FDA4AF" : "#5EEAD4"}
                >
                  {delta >= 0 ? "+" : ""}
                  {delta.toFixed(3)}
                </text>
              </g>
            );
          })}

          <text
            x={zeroX}
            y={height - 8}
            textAnchor="middle"
            fontSize={10.5}
            fontFamily="JetBrains Mono, monospace"
            fill="#6E839B"
          >
            0.000 (no change)
          </text>
        </svg>
      </div>
    </div>
  );
}
