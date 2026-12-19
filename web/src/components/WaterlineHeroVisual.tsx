import { motion } from "framer-motion";
import { AlertOctagon, CheckCircle2 } from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

interface TelemetryBar {
  label: string;
  sublabel: string;
  deltaLabel: string;
  pctY: number; // height relative to waterline (positive = safe above, negative = breach below)
  tone: "pass" | "neutral" | "fail";
  delay: number;
}

const BARS: TelemetryBar[] = [
  {
    label: "Overall",
    sublabel: "n=8,000",
    deltaLabel: "+0.97 pp",
    pctY: 42,
    tone: "pass",
    delay: 0.12,
  },
  {
    label: "EU · SMB",
    sublabel: "n=612",
    deltaLabel: "+1.14 pp",
    pctY: 50,
    tone: "pass",
    delay: 0.18,
  },
  {
    label: "NA · Mobile",
    sublabel: "n=1,240",
    deltaLabel: "+0.62 pp",
    pctY: 30,
    tone: "neutral",
    delay: 0.24,
  },
  {
    label: "LATAM",
    sublabel: "n=980",
    deltaLabel: "-0.48 pp",
    pctY: 16,
    tone: "neutral",
    delay: 0.3,
  },
  {
    label: "APAC · >422",
    sublabel: "n=514",
    deltaLabel: "-3.89 pp",
    pctY: -48,
    tone: "fail",
    delay: 0.38,
  },
];

export function WaterlineHeroVisual() {
  const waterlineY = 128;

  return (
    <div className="hull-panel crop-marks p-5 sm:p-6 overflow-hidden">
      {/* Instrument header */}
      <div className="flex items-center justify-between gap-2 pb-4 border-b border-[rgba(148,184,218,0.12)]">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-2 w-2 rounded-full bg-signal" />
          <span className="font-mono-tabular text-[11px] tracking-[0.14em] uppercase text-[#9BB0C5]">
            fraud_demo · Load-Line Check
          </span>
        </div>
        <span className="font-mono-tabular text-[10px] tracking-[0.1em] uppercase px-2 py-0.5 rounded-full border border-[#FB7185]/35 bg-[#FB7185]/10 text-[#FDA4AF] whitespace-nowrap shrink-0">
          Limit −2.0 pp
        </span>
      </div>

      {/* Verdict contrast strip */}
      <div className="grid grid-cols-2 gap-2.5 mt-4">
        <div className="rounded-lg border border-[rgba(148,184,218,0.12)] bg-[#0A1017]/80 px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[11px] text-[#9BB0C5]">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#2DD4BF]" aria-hidden="true" />
            <span>Naive overall gate</span>
          </div>
          <p className="font-mono-tabular text-sm font-semibold text-[#2DD4BF] mt-1">
            PASS <span className="text-[#6E839B] font-normal">(+0.97 pp)</span>
          </p>
        </div>
        <div className="rounded-lg border border-[#FB7185]/30 bg-[#FB7185]/[0.07] px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[11px] text-[#FDA4AF]">
            <AlertOctagon className="w-3.5 h-3.5 text-[#FB7185]" aria-hidden="true" />
            <span>Plimsoll slice gate</span>
          </div>
          <p className="font-mono-tabular text-sm font-semibold text-[#FB7185] mt-1">
            FAIL <span className="text-[#FDA4AF]/75 font-normal">(−3.89 pp)</span>
          </p>
        </div>
      </div>

      {/* Calibrated SVG cross-section */}
      <div className="mt-5 rounded-lg bg-[#070B11] border border-[rgba(148,184,218,0.1)] p-3">
        <svg
          viewBox="0 0 424 226"
          className="w-full h-auto"
          role="img"
          aria-label="Illustration comparing overall accuracy improvement against the APAC high-amount slice breaching the -2.0 percentage point Plimsoll load line"
        >
          {/* Danger zone below waterline */}
          <rect
            x="56"
            y={waterlineY}
            width="360"
            height={226 - waterlineY - 26}
            fill="url(#breachGrad)"
          />
          <defs>
            <linearGradient id="breachGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#FB7185" stopOpacity="0.18" />
              <stop offset="100%" stopColor="#FB7185" stopOpacity="0.02" />
            </linearGradient>
          </defs>

          {/* Subtle horizontal calibration rules */}
          {[48, 88, 168].map((y) => (
            <line
              key={y}
              x1="56"
              y1={y}
              x2="414"
              y2={y}
              stroke="rgba(148, 184, 218, 0.08)"
              strokeDasharray="3 4"
            />
          ))}

          {/* Scale labels cleanly inside left axis gutter */}
          <text
            x="48"
            y="51"
            textAnchor="end"
            fontSize="9"
            fill="#6E839B"
            fontFamily="JetBrains Mono, monospace"
          >
            +1.5
          </text>
          <text
            x="48"
            y="91"
            textAnchor="end"
            fontSize="9"
            fill="#6E839B"
            fontFamily="JetBrains Mono, monospace"
          >
            0.0
          </text>
          <text
            x="48"
            y={waterlineY + 3}
            textAnchor="end"
            fontSize="9"
            fontWeight="600"
            fill="#38BDF8"
            fontFamily="JetBrains Mono, monospace"
          >
            −2.0
          </text>
          <text
            x="48"
            y="171"
            textAnchor="end"
            fontSize="9"
            fill="#6E839B"
            fontFamily="JetBrains Mono, monospace"
          >
            −3.5
          </text>

          {/* Subtle Plimsoll Load-Line caption aligned right above breach column */}
          <text
            x="408"
            y={waterlineY - 6}
            textAnchor="end"
            fontSize="8.5"
            letterSpacing="0.08em"
            fill="#38BDF8"
            fontFamily="JetBrains Mono, monospace"
          >
            LOAD LINE
          </text>

          {/* Slice bars */}
          {BARS.map((bar, i) => {
            const x = 72 + i * 68;
            const barW = 42;
            const isBreach = bar.pctY < 0;
            const barH = Math.abs(bar.pctY);
            const targetY = isBreach ? waterlineY : waterlineY - barH;
            const fill =
              bar.tone === "fail"
                ? "#FB7185"
                : bar.tone === "pass"
                  ? "#2DD4BF"
                  : "#38BDF8";
            const fillOpacity = bar.tone === "neutral" ? 0.55 : 0.9;

            return (
              <g key={bar.label}>
                <motion.rect
                  x={x}
                  y={targetY}
                  width={barW}
                  height={barH}
                  rx="4"
                  fill={fill}
                  fillOpacity={fillOpacity}
                  initial={{ scaleY: 0, opacity: 0 }}
                  animate={{ scaleY: 1, opacity: 1 }}
                  transition={{ duration: 0.55, delay: bar.delay, ease: EASE }}
                  style={{
                    transformBox: "fill-box",
                    transformOrigin: isBreach ? "50% 0%" : "50% 100%",
                  }}
                />
                <motion.text
                  x={x + barW / 2}
                  y={isBreach ? targetY + barH + 14 : targetY - 6}
                  textAnchor="middle"
                  fontSize="9.5"
                  fontWeight="600"
                  fill={bar.tone === "fail" ? "#FDA4AF" : "#E9F0F6"}
                  fontFamily="JetBrains Mono, monospace"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.35, delay: bar.delay + 0.25 }}
                >
                  {bar.deltaLabel}
                </motion.text>
                <text
                  x={x + barW / 2}
                  y="214"
                  textAnchor="middle"
                  fontSize="8.8"
                  fill={bar.tone === "fail" ? "#FDA4AF" : "#9BB0C5"}
                  fontFamily="Plus Jakarta Sans, sans-serif"
                >
                  {bar.label}
                </text>
              </g>
            );
          })}

          {/* Painted Plimsoll load line */}
          <motion.line
            x1="54"
            y1={waterlineY}
            x2="412"
            y2={waterlineY}
            stroke="#38BDF8"
            strokeWidth="2"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.75, ease: EASE }}
          />
          <circle cx="410" cy={waterlineY} r="4" fill="#070B11" stroke="#38BDF8" strokeWidth="1.8" />
        </svg>
      </div>

      {/* Caption footer */}
      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#9BB0C5] font-mono-tabular">
        <span>
          Slice: <span className="text-[#E9F0F6]">amount &gt; 422.06 ∧ APAC</span>
        </span>
        <span className="text-[#FDA4AF]">p_adj = 0.0130 · BH-FDR</span>
      </div>
    </div>
  );
}
