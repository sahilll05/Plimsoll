import { motion } from "framer-motion";
import { AlertOctagon, CheckCircle2 } from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

interface TelemetryBar {
  label: string;
  deltaLabel: string;
  pctY: number;
  tone: "pass" | "neutral" | "fail";
  delay: number;
}

const BARS: TelemetryBar[] = [
  { label: "Overall", deltaLabel: "+0.97 pp", pctY: 42, tone: "pass", delay: 0.1 },
  { label: "EU · SMB", deltaLabel: "+1.14 pp", pctY: 50, tone: "pass", delay: 0.16 },
  { label: "NA · Mobile", deltaLabel: "+0.62 pp", pctY: 30, tone: "neutral", delay: 0.22 },
  { label: "LATAM", deltaLabel: "-0.48 pp", pctY: 16, tone: "neutral", delay: 0.28 },
  { label: "APAC · >422", deltaLabel: "-3.89 pp", pctY: -48, tone: "fail", delay: 0.34 },
];

export function WaterlineHeroVisual() {
  const waterlineY = 128;

  return (
    <div className="hull-panel crop-marks p-5 sm:p-6 overflow-hidden">
      <div className="flex items-center justify-between gap-2 pb-4 border-b border-[#27272A]">
        <div className="flex items-center gap-2">
          <span className="inline-flex h-2 w-2 rounded-full bg-[#F97316]" />
          <span className="font-mono-tabular text-[11px] tracking-[0.14em] uppercase text-[#A1A1AA]">
            fraud_demo · Load-Line Check
          </span>
        </div>
        <span className="font-mono-tabular text-[10px] tracking-[0.1em] uppercase px-2 py-0.5 rounded border border-[#991B1B] bg-[#1C0F11] text-[#FCA5A5] whitespace-nowrap shrink-0">
          Limit −2.0 pp
        </span>
      </div>

      <div className="grid grid-cols-2 gap-2.5 mt-4">
        <div className="rounded-md border border-[#27272A] bg-[#09090B] px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[11px] text-[#A1A1AA]">
            <CheckCircle2 className="w-3.5 h-3.5 text-[#22C55E]" aria-hidden="true" />
            <span>Naive overall gate</span>
          </div>
          <p className="font-mono-tabular text-sm font-semibold text-[#4ADE80] mt-1">
            PASS <span className="text-[#71717A] font-normal">(+0.97 pp)</span>
          </p>
        </div>
        <div className="rounded-md border border-[#7F1D1D] bg-[#180C0E] px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[11px] text-[#FCA5A5]">
            <AlertOctagon className="w-3.5 h-3.5 text-[#EF4444]" aria-hidden="true" />
            <span>Plimsoll slice gate</span>
          </div>
          <p className="font-mono-tabular text-sm font-semibold text-[#F87171] mt-1">
            FAIL <span className="text-[#FCA5A5]/70 font-normal">(−3.89 pp)</span>
          </p>
        </div>
      </div>

      <div className="mt-5 rounded-md bg-[#09090B] border border-[#27272A] p-3">
        <svg
          viewBox="0 0 424 226"
          className="w-full h-auto"
          role="img"
          aria-label="Illustration comparing overall accuracy improvement against the APAC high-amount slice breaching the -2.0 percentage point Plimsoll load line"
        >
          <rect
            x="56"
            y={waterlineY}
            width="360"
            height={226 - waterlineY - 26}
            fill="rgba(239, 68, 68, 0.08)"
          />

          {[48, 88, 168].map((y) => (
            <line
              key={y}
              x1="56"
              y1={y}
              x2="414"
              y2={y}
              stroke="#27272A"
              strokeDasharray="3 4"
            />
          ))}

          <text x="48" y="51" textAnchor="end" fontSize="9" fill="#71717A" fontFamily="JetBrains Mono, monospace">
            +1.5
          </text>
          <text x="48" y="91" textAnchor="end" fontSize="9" fill="#71717A" fontFamily="JetBrains Mono, monospace">
            0.0
          </text>
          <text
            x="48"
            y={waterlineY + 3}
            textAnchor="end"
            fontSize="9"
            fontWeight="600"
            fill="#F97316"
            fontFamily="JetBrains Mono, monospace"
          >
            −2.0
          </text>
          <text x="48" y="171" textAnchor="end" fontSize="9" fill="#71717A" fontFamily="JetBrains Mono, monospace">
            −3.5
          </text>

          <text
            x="408"
            y={waterlineY - 6}
            textAnchor="end"
            fontSize="8.5"
            letterSpacing="0.08em"
            fill="#F97316"
            fontFamily="JetBrains Mono, monospace"
          >
            LOAD LINE
          </text>

          {BARS.map((bar, i) => {
            const x = 72 + i * 68;
            const barW = 42;
            const isBreach = bar.pctY < 0;
            const barH = Math.abs(bar.pctY);
            const targetY = isBreach ? waterlineY : waterlineY - barH;
            const fill =
              bar.tone === "fail" ? "#EF4444" : bar.tone === "pass" ? "#22C55E" : "#52525B";
            const fillOpacity = bar.tone === "neutral" ? 0.85 : 0.9;

            return (
              <g key={bar.label}>
                <motion.rect
                  x={x}
                  y={targetY}
                  width={barW}
                  height={barH}
                  rx="2"
                  fill={fill}
                  fillOpacity={fillOpacity}
                  initial={{ scaleY: 0, opacity: 0 }}
                  animate={{ scaleY: 1, opacity: 1 }}
                  transition={{ duration: 0.5, delay: bar.delay, ease: EASE }}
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
                  fill={bar.tone === "fail" ? "#FCA5A5" : "#FAFAFA"}
                  fontFamily="JetBrains Mono, monospace"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ duration: 0.3, delay: bar.delay + 0.22 }}
                >
                  {bar.deltaLabel}
                </motion.text>
                <text
                  x={x + barW / 2}
                  y="214"
                  textAnchor="middle"
                  fontSize="8.8"
                  fill={bar.tone === "fail" ? "#FCA5A5" : "#A1A1AA"}
                  fontFamily="Plus Jakarta Sans, sans-serif"
                >
                  {bar.label}
                </text>
              </g>
            );
          })}

          <motion.line
            x1="54"
            y1={waterlineY}
            x2="412"
            y2={waterlineY}
            stroke="#F97316"
            strokeWidth="2"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.7, ease: EASE }}
          />
          <circle cx="410" cy={waterlineY} r="3.5" fill="#09090B" stroke="#F97316" strokeWidth="1.8" />
        </svg>
      </div>

      <div className="mt-3.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#A1A1AA] font-mono-tabular">
        <span>
          Slice: <span className="text-[#FAFAFA]">amount &gt; 422.06 ∧ APAC</span>
        </span>
        <span className="text-[#FCA5A5]">p_adj = 0.0130 · BH-FDR</span>
      </div>
    </div>
  );
}
