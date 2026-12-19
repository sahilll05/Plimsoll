import { useEffect } from "react";
import { createPortal } from "react-dom";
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
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKey);
    };
  }, [slice, onClose]);

  const parents = slice
    ? slice.parents
        .map((pid) => allSlices.find((s) => s.id === pid))
        .filter((s): s is SliceResult => Boolean(s))
    : [];

  return createPortal(
    <AnimatePresence>
      {slice && (
        <motion.div
          key="slice-drawer-backdrop"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.18 }}
          onClick={(e) => {
            if (e.target === e.currentTarget) onClose();
          }}
          className="fixed inset-0 z-50 flex justify-end bg-black/75"
          role="dialog"
          aria-modal="true"
          aria-label={`Slice details for ${slice.definition}`}
        >
          <motion.div
            key={slice.id}
            initial={{ x: "100%" }}
            animate={{ x: 0 }}
            exit={{ x: "100%" }}
            transition={{ duration: 0.24, ease: EASE }}
            className="w-full max-w-md bg-[#0E0E11] border-l border-[#27272A] h-full shadow-2xl p-6 overflow-y-auto flex flex-col gap-5"
          >
            <div className="flex items-start justify-between gap-4 border-b border-[#27272A] pb-4">
              <div className="min-w-0">
                <div className="flex items-center gap-2">
                  <p className="font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-[#F97316] font-medium">
                    Slice Detail · Depth {slice.depth}
                  </p>
                  {slice.protected && (
                    <span className="inline-flex items-center gap-1 font-mono-tabular text-[10px] px-1.5 py-0.5 rounded bg-[#F59E0B]/15 text-[#FBBF24] border border-[#F59E0B]/35">
                      <Shield className="w-3 h-3" aria-hidden="true" />
                      Protected
                    </span>
                  )}
                </div>
                <h3 className="font-mono-tabular text-sm font-semibold text-[#FAFAFA] mt-2 break-all">
                  {slice.definition}
                </h3>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close slice drawer"
                className="p-2 rounded-md border border-[#27272A] bg-[#18181B] hover:bg-[#27272A] text-[#A1A1AA] hover:text-[#FAFAFA] transition cursor-pointer shrink-0"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <dl className="grid grid-cols-2 gap-3 text-sm">
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  Support (n)
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#FAFAFA] mt-1">
                  {slice.n.toLocaleString()}
                </dd>
              </div>
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  Classification
                </dt>
                <dd
                  className={`font-mono-tabular text-sm font-semibold mt-1 uppercase ${
                    slice.classification === "regression"
                      ? "text-[#F87171]"
                      : slice.classification === "suspected"
                        ? "text-[#FBBF24]"
                        : slice.classification === "improvement"
                          ? "text-[#4ADE80]"
                          : "text-[#A1A1AA]"
                  }`}
                >
                  {slice.classification}
                </dd>
              </div>
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  Baseline
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#A1A1AA] mt-1">
                  {slice.baseline !== null ? slice.baseline.toFixed(4) : "—"}
                </dd>
              </div>
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  Candidate
                </dt>
                <dd className="font-mono-tabular text-base font-semibold text-[#FAFAFA] mt-1">
                  {slice.candidate !== null ? slice.candidate.toFixed(4) : "—"}
                </dd>
              </div>
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  Delta (95% CI)
                </dt>
                <dd
                  className={`font-mono-tabular text-base font-semibold mt-1 ${
                    slice.delta !== null && slice.delta < 0 ? "text-[#F87171]" : "text-[#4ADE80]"
                  }`}
                >
                  {slice.delta !== null
                    ? `${slice.delta >= 0 ? "+" : ""}${slice.delta.toFixed(4)}`
                    : "—"}
                  {slice.ci95 && (
                    <span className="text-[11px] font-normal text-[#71717A] block mt-0.5">
                      [{slice.ci95[0].toFixed(4)}, {slice.ci95[1].toFixed(4)}]
                    </span>
                  )}
                </dd>
              </div>
              <div className="p-3.5 bg-[#141418] border border-[#27272A] rounded-lg">
                <dt className="font-mono-tabular text-[10px] uppercase tracking-[0.1em] text-[#71717A]">
                  p_raw / p_adj
                </dt>
                <dd className="font-mono-tabular text-xs font-semibold text-[#FAFAFA] mt-1.5 space-y-0.5">
                  <div>raw: {slice.p_raw.toExponential(2)}</div>
                  <div className="text-[#F97316]">adj: {slice.p_adjusted.toExponential(2)}</div>
                </dd>
              </div>
            </dl>

            {slice.b !== null && slice.c !== null && (
              <div className="p-4 border border-[#27272A] bg-[#09090B] rounded-lg space-y-2">
                <p className="font-mono-tabular text-[11px] uppercase tracking-[0.12em] text-[#A1A1AA] font-medium">
                  McNemar Discordant Pairs ({slice.test})
                </p>
                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div>
                    <span className="text-[#71717A] block">Baseline right, Cand wrong (b)</span>
                    <span className="font-mono-tabular text-lg font-semibold text-[#F87171]">
                      {slice.b}
                    </span>
                  </div>
                  <div>
                    <span className="text-[#71717A] block">Baseline wrong, Cand right (c)</span>
                    <span className="font-mono-tabular text-lg font-semibold text-[#4ADE80]">
                      {slice.c}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {parents.length > 0 && (
              <div className="space-y-2.5">
                <p className="font-mono-tabular text-[11px] uppercase tracking-[0.12em] text-[#A1A1AA] font-medium">
                  Parent Slices (Simpson&apos;s Paradox Check)
                </p>
                {parents.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => onSelectSlice(p)}
                    className="w-full text-left p-3 border border-[#27272A] bg-[#141418] rounded-lg hover:border-[#3F3F46] hover:bg-[#18181B] transition text-xs flex justify-between items-center gap-3 cursor-pointer"
                  >
                    <span className="font-mono-tabular text-[#FAFAFA] truncate">
                      {p.definition}
                    </span>
                    <span
                      className={`font-mono-tabular font-semibold shrink-0 ${
                        p.delta !== null && p.delta < 0 ? "text-[#F87171]" : "text-[#4ADE80]"
                      }`}
                    >
                      {p.delta !== null ? `${p.delta >= 0 ? "+" : ""}${p.delta.toFixed(4)}` : "—"}{" "}
                      <span className="text-[#71717A] font-normal">(n={p.n})</span>
                    </span>
                  </button>
                ))}
              </div>
            )}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>,
    document.body
  );
}
