import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Anchor,
  ArrowRight,
  FileCode2,
  Fingerprint,
  GitBranch,
  Layers,
  ShieldCheck,
} from "lucide-react";

const EASE = [0.22, 1, 0.36, 1] as const;

const FLOW_STEPS = [
  {
    id: "ingest",
    num: "01",
    title: "Ingest Logs & Policy",
    short: "Paired CSV + YAML rules",
    Icon: FileCode2,
    detail:
      "Load baseline and candidate predictions on the exact same rows alongside a strict Pydantic-validated YAML policy. Nothing leaves your browser — the pure-Python wheel executes inside Pyodide WebAssembly.",
    meta: "CSV / Parquet · extra='forbid'",
  },
  {
    id: "slice",
    num: "02",
    title: "Discover Slices",
    short: "Auto depth ≤ 2 cohorts",
    Icon: Layers,
    detail:
      "Automatically partitions categorical features and binned numerics into single-feature and pairwise slices meeting min_slice_support, plus any explicit protected_slices you declare.",
    meta: "51+ cohorts · Simpson check",
  },
  {
    id: "test",
    num: "03",
    title: "Verify Statistically",
    short: "Paired tests + BH-FDR",
    Icon: GitBranch,
    detail:
      "Runs exact McNemar tests (accuracy) or paired bootstrap resampling with Benjamini–Hochberg FDR correction across all tested slices, preventing noisy small cohorts from triggering false alarms.",
    meta: "α = 0.05 · 0.002 null false-fail",
  },
  {
    id: "audit",
    num: "04",
    title: "Seal Audit Hashes",
    short: "SHA-256 reproducibility",
    Icon: Fingerprint,
    detail:
      "Embeds tool version, canonical SHA-256 data hash, canonical policy hash, and RNG seed in every report so any engineer or auditor can replay the exact same verdict months later.",
    meta: "Deterministic replay",
  },
  {
    id: "gate",
    num: "05",
    title: "Enforce the Gate",
    short: "PASS / WARN / FAIL",
    Icon: ShieldCheck,
    detail:
      "Emits a machine-readable verdict with named slice evidence, forest plot, exit codes for GitHub Actions CI, and downloadable JSON, Markdown PR comment, and offline HTML reports.",
    meta: "CI Action · CLI · Library · Web",
  },
] as const;

export function ProjectFlow() {
  const [activeId, setActiveId] = useState<(typeof FLOW_STEPS)[number]["id"]>("test");
  const active = FLOW_STEPS.find((s) => s.id === activeId) ?? FLOW_STEPS[0];

  return (
    <section id="how-it-works" className="space-y-5" aria-labelledby="flow-heading">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="font-mono-tabular text-[11px] uppercase tracking-[0.18em] text-[#F97316]">
            [ 01 // How Plimsoll Works ]
          </p>
          <h2
            id="flow-heading"
            className="font-display text-2xl sm:text-3xl font-semibold tracking-tight text-[#FAFAFA] mt-1.5"
          >
            Five calibrated stages from prediction log to verdict
          </h2>
        </div>
        <p className="text-sm text-[#A1A1AA] max-w-md">
          Select any stage to see how Plimsoll replaces gut-feel aggregate checks with an
          enforceable, auditable release threshold.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        {FLOW_STEPS.map((step, idx) => {
          const isActive = step.id === activeId;
          const Icon = step.Icon;
          return (
            <button
              key={step.id}
              type="button"
              onClick={() => setActiveId(step.id)}
              onMouseEnter={() => setActiveId(step.id)}
              className={`group relative text-left rounded-lg p-4 border transition-colors cursor-pointer ${
                isActive
                  ? "bg-[#18181B] border-[#52525B]"
                  : "bg-[#111114] border-[#27272A] hover:border-[#3F3F46]"
              }`}
            >
              {isActive && (
                <motion.div
                  layoutId="flow-active-bar"
                  transition={{ duration: 0.24, ease: EASE }}
                  className="absolute top-0 left-0 right-0 h-[2px] rounded-t-lg bg-[#F97316]"
                />
              )}
              <div className="flex items-center justify-between gap-2">
                <span
                  className={`inline-flex items-center justify-center w-8 h-8 rounded-md border ${
                    isActive
                      ? "bg-[#F97316]/12 border-[#F97316]/45 text-[#F97316]"
                      : "bg-[#09090B] border-[#27272A] text-[#A1A1AA] group-hover:text-[#FAFAFA]"
                  }`}
                >
                  <Icon className="w-4 h-4" strokeWidth={1.6} aria-hidden="true" />
                </span>
                <div className="flex items-center gap-1.5">
                  <span className="font-mono-tabular text-[11px] text-[#71717A]">{step.num}</span>
                  {idx < FLOW_STEPS.length - 1 && (
                    <ArrowRight className="hidden lg:block w-3 h-3 text-[#52525B]" aria-hidden="true" />
                  )}
                </div>
              </div>
              <h3 className="font-display text-sm font-semibold text-[#FAFAFA] mt-3">
                {step.title}
              </h3>
              <p className="text-xs text-[#A1A1AA] mt-1">{step.short}</p>
            </button>
          );
        })}
      </div>

      <div className="grid lg:grid-cols-12 gap-4">
        <div className="lg:col-span-8 hull-panel p-5 min-h-[112px] flex flex-col justify-center">
          <AnimatePresence mode="wait">
            <motion.div
              key={active.id}
              initial={{ opacity: 0, y: 6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18, ease: EASE }}
              className="space-y-2"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono-tabular text-xs font-medium text-[#F97316]">
                  STAGE {active.num} · {active.title.toUpperCase()}
                </span>
                <span className="font-mono-tabular text-[11px] px-2 py-0.5 rounded bg-[#09090B] border border-[#27272A] text-[#A1A1AA]">
                  {active.meta}
                </span>
              </div>
              <p className="text-sm leading-relaxed text-[#D4D4D8]">{active.detail}</p>
            </motion.div>
          </AnimatePresence>
        </div>

        <div className="lg:col-span-4 rounded-lg border border-[#3F3F46] bg-[#141311] p-5 flex flex-col justify-center gap-2">
          <div className="flex items-center gap-2 text-[#F59E0B]">
            <Anchor className="w-4 h-4 shrink-0" strokeWidth={1.6} aria-hidden="true" />
            <span className="font-mono-tabular text-[11px] uppercase tracking-[0.14em]">
              Why “Plimsoll”? (1876)
            </span>
          </div>
          <p className="text-xs leading-relaxed text-[#D4D4D8]">
            MP Samuel Plimsoll ended overloaded “coffin ships” by making a painted load line
            mandatory on every hull. Your YAML policy is that line — if a model crosses it on any
            slice, it doesn&apos;t ship.
          </p>
        </div>
      </div>
    </section>
  );
}
