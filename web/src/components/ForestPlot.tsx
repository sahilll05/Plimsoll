import type { SliceResult } from "../types/releasegate";

interface ForestPlotProps {
  slices: SliceResult[];
  onSelectSlice: (slice: SliceResult) => void;
}

const COLOR_MAP: Record<string, string> = {
  regression: "#dc2626",
  suspected: "#d97706",
  improvement: "#16a34a",
  ok: "#2563eb",
};

export function ForestPlot({ slices, onSelectSlice }: ForestPlotProps) {
  const plotted = slices
    .filter((s) => s.delta !== null && s.ci95 !== null)
    .slice(0, 15);

  if (plotted.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No numeric slice deltas available to plot.
      </p>
    );
  }

  const width = 760;
  const rowH = 28;
  const padL = 260;
  const padR = 32;
  const padT = 24;
  const height = padT + rowH * plotted.length + 32;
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
    <div className="overflow-x-auto">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full min-w-[560px]"
        role="img"
        aria-label="Forest plot of slice metric deltas and 95% confidence intervals"
      >
        <line
          x1={zeroX}
          y1={padT - 8}
          x2={zeroX}
          y2={height - 24}
          stroke="#64748b"
          strokeDasharray="4 3"
          strokeWidth={1.2}
        />
        {plotted.map((slc, idx) => {
          const cy = padT + idx * rowH + rowH / 2;
          const ci = slc.ci95 as [number, number];
          const delta = slc.delta as number;
          const x1 = xPos(ci[0]);
          const x2 = xPos(ci[1]);
          const xm = xPos(delta);
          const color = COLOR_MAP[slc.classification] ?? "#2563eb";
          const label =
            slc.definition.length > 34
              ? `${slc.definition.slice(0, 31)}...`
              : slc.definition;

          return (
            <g
              key={slc.id}
              className="cursor-pointer"
              tabIndex={0}
              role="button"
              aria-label={`Inspect slice ${slc.definition}, delta ${delta.toFixed(4)}`}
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
              <text
                x={padL - 8}
                y={cy + 4}
                textAnchor="end"
                fontSize={11}
                fill="#1e293b"
              >
                {label}
              </text>
              <line
                x1={x1}
                y1={cy}
                x2={x2}
                y2={cy}
                stroke={color}
                strokeWidth={2.2}
              />
              <circle cx={xm} cy={cy} r={4.5} fill={color} />
            </g>
          );
        })}
        <text
          x={zeroX}
          y={height - 6}
          textAnchor="middle"
          fontSize={11}
          fill="#475569"
        >
          0.0 (no change)
        </text>
      </svg>
    </div>
  );
}
