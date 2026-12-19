import { useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Shield, X } from "lucide-react";
import type { SliceResult } from "../types/plimsoll";

const EASE = [0.22, 1, 0.36, 1] as const;

interface SliceDrawerProps {
  slice: SliceResult | null;
  allSlices: SliceResult[];
  onClose: () => void;
  onSelectSlice: (slice: SliceResult) => void;
}

export function SliceDrawer({
  slice,
  allSlices,
  onClose,
  onSelectSlice,
}: SliceDrawerProps) {
  useEffect(() => {
    if (!slice) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [slice, onClose]);

  const parents = slice
    ? slice.parents
        .map((pid) => allSlices.find((s) => s.id === pid))
        .filter((s): s is SliceResult => Boolean(s))
    : [];

  return (
    <AnimatePresence>
      {slice && (
        <motion.div
          key="slice-drawer-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.2 }}
          onClick={(e) => {
            if (e.target === e.currentTarget) onClose();
          }}
          className="fixed inset-0 z-50 flex justify-end bg-[#04070B]/70 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-label={`Slice details for ${slice.definition}`}
        >
          <motion.div
            key={slice.id}
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ duration: 0.28, ease: EASE }}
            className="w-full max-w-md bg-[#0B121B] border-l border-[rgba(148,184,218,0.18)] h-full shadow-2xl p-6 overflow-y-auto flex flex-col gap-5"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[rgba(148,184,218,0.14)] pb-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-signal font-medium">
                    Slice Detail · Depth {slice.depth}
                  </p>
                  {slice.protected && (
                    <span className="inline-flex items-center gap-1 font-mono-tabular text-[10px] px-1.5 py-0.5 rounded bg-brass/15 text-brass border border-brass/30">
                      <Shield className="w-3 h-3" aria-hidden="true" />
                      Protected
                    </span>
                  )}
                </div>
                <h3 className="font-mono-tabular text-sm font-semibold text-[#E9F0F6] mt-2 break-all">
                  {slice.definition}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close slice drawer"
                className="p-2 rounded-lg border border-[rgba(148,184,218,0.16)] hover:bg-[#141E2C] text-[#9BB0C5] hover:text-[#E9F0F6] transition cursor-pointer shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  Support (n)
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#E9F0F6] mt-1">
                  {slice.n.toLocaleString()}
                </dd>
              </div>
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  Classification
                </dt>
                <dd
                  className={`font-mono-tabular text-sm font-semibold mt-1 uppercase ${
                    slice.classification === "regression"
                      ? "text-[#FDA4AF]"
                      : slice.classification === "suspected"
                        ? "text-[#FCD34D]"
                        : slice.classification === "improvement"
                          ? "text-[#5EEAD4]"
                          : "text-[#9BB0C5]"
                  }`}
                >
                  {slice.classification}
                </dd>
              </div>
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  Baseline
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#9BB0C5] mt-1">
                  {slice.baseline !== null ? slice.baseline.toFixed(4) : "—"}
                </dd>
              </div>
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  Candidate
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#E9F0F6] mt-1">
                  {slice.candidate !== null ? slice.candidate.toFixed(4) : "—"}
                </dd>
              </div>
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  Delta (95% CI)
                </dt>
                <dd
                  className={`font-mono-tabular text-base font-semibold mt-1 ${
                    slice.delta !== null && slice.delta < 0 ? "text-[#FDA4AF]" : "text-[#5EEAD4]"
                  }`}
                >
                  {slice.delta !== null
                    ? `${slice.delta >= 0 ? "+" : ""}${slice.delta.toFixed(4)}`
                    : "—"}
                  {slice.ci95 && (
                    <span className="text-[11px] font-normal text-[#6E839B] block mt-0.5">
                      [{slice.ci95[0].toFixed(4)}, {slice.ci95[1].toFixed(4)}]
                    </span>
                  )}
                </dd>
              </div>
              <div className="p-3.5 bg-[#0F1824] border border-[rgba(148,184,218,0.12)] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#6E839B]">
                  p_raw / p_adj
                </dt>
                <dd className="font-mono-tabular text-xs font-semibold text-[#E9F0F6] mt-1.5 space-y-0.5">
                  <div>raw: {slice.p_raw.toExponential(2)}</div>
                  <div className="text-signal">adj: {slice.p_adjusted.toExponential(2)}</div>
                </dd>
              </div>
            </dl>

            {slice.b !== null && slice.c !== null && (
              <div className="p-4 border border-[rgba(148,184,218,0.16)] bg-[#0A111A] rounded-lg space-y-2">
                <p className="font-mono-tabular text-[11px] uppercase tracking-[0.12em] text-signal font-medium">
                  McNemar Discordant Pairs ({slice.test})
                </p>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-[#6E839B] block">Baseline right, Cand wrong (b)</span>
                    <span className="font-mono-tabular text-lg font-semibold text-[#FDA4AF]">
                      {slice.b}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#6E839B] block">Baseline wrong, Cand right (c)</span>
                    <span className="font-mono-tabular text-lg font-semibold text-[#5EEAD4]">
                      {slice.c}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {parents.length > 0 && (
              <div className="space-y-2.5">
                <p className="font-mono-tabular text-[11px] uppercase tracking-[0.12em] text-[#9BB0C5] font-medium">
                  Parent Slices (Simpson&apos;s Paradox Check)
                </p>
                {parents.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => onSelectSlice(p)}
                    className="w-full text-left p-3 border border-[rgba(148,184,218,0.14)] bg-[#0F1824] rounded-lg hover:border-signal/45 hover:bg-[#142030] transition text-xs flex justify-between items-center gap-3 cursor-pointer"
                  >
                    <span className="font-mono-tabular text-[#E9F0F6] truncate">
                      {p.definition}
                    </span>
                    <span
                      className={`font-mono-tabular font-semibold shrink-0 ${
                        p.delta !== null && p.delta < 0 ? "text-[#FDA4AF]" : "text-[#5EEAD4]"
                      }`}
                    >
                      {p.delta !== null ? `${p.delta >= 0 ? "+" : ""}${p.delta.toFixed(4)}` : "—"}{" "}
                      <span className="text-[#6E839B] font-normal">(n={p.n})</span>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
