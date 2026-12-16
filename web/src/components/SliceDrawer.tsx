import { X } from "lucide-react";
import type { SliceResult } from "../types/releasegate";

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
  if (!slice) return null;

  const parents = slice.parents
    .map((pid) => allSlices.find((s) => s.id === pid))
    .filter((s): s is SliceResult => Boolean(s));

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-slate-900/40"
      role="dialog"
      aria-modal="true"
      aria-label={`Slice details for ${slice.definition}`}
    >
      <div className="w-full max-w-md bg-white h-full shadow-xl p-6 overflow-y-auto flex flex-col gap-5">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-3">
          <div>
            <p className="text-xs uppercase tracking-wide text-slate-500 font-semibold">
              Slice Detail (depth {slice.depth})
            </p>
            <h3 className="font-mono text-sm font-bold text-slate-900 mt-1 break-all">
              {slice.definition}
            </h3>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close slice drawer"
            className="p-1.5 rounded-md hover:bg-slate-100 text-slate-600"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <dl className="grid grid-cols-2 gap-3 text-sm">
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">Support (n)</dt>
            <dd className="font-semibold text-slate-900 mt-0.5">
              {slice.n.toLocaleString()}
            </dd>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">Classification</dt>
            <dd className="font-semibold text-slate-900 mt-0.5 uppercase">
              {slice.classification}
            </dd>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">Baseline</dt>
            <dd className="font-semibold text-slate-900 mt-0.5">
              {slice.baseline !== null ? slice.baseline.toFixed(4) : "—"}
            </dd>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">Candidate</dt>
            <dd className="font-semibold text-slate-900 mt-0.5">
              {slice.candidate !== null ? slice.candidate.toFixed(4) : "—"}
            </dd>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">Delta (95% CI)</dt>
            <dd className="font-semibold text-slate-900 mt-0.5">
              {slice.delta !== null ? slice.delta.toFixed(4) : "—"}{" "}
              {slice.ci95 && (
                <span className="text-xs text-slate-500 block">
                  [{slice.ci95[0].toFixed(4)}, {slice.ci95[1].toFixed(4)}]
                </span>
              )}
            </dd>
          </div>
          <div className="p-3 bg-slate-50 rounded-lg">
            <dt className="text-xs text-slate-500">p_raw / p_adjusted</dt>
            <dd className="font-semibold text-slate-900 mt-0.5">
              {slice.p_raw.toExponential(2)} / {slice.p_adjusted.toExponential(2)}
            </dd>
          </div>
        </dl>

        {slice.b !== null && slice.c !== null && (
          <div className="p-3 border border-slate-200 rounded-lg text-sm">
            <p className="font-semibold text-slate-800">
              McNemar Discordant Pairs ({slice.test})
            </p>
            <p className="text-slate-600 mt-1">
              b (baseline right, candidate wrong): <strong>{slice.b}</strong> · c
              (baseline wrong, candidate right): <strong>{slice.c}</strong>
            </p>
          </div>
        )}

        {parents.length > 0 && (
          <div className="space-y-2">
            <p className="text-xs uppercase tracking-wide text-slate-500 font-semibold">
              Parent Slices (Simpson&apos;s Paradox Check)
            </p>
            {parents.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => onSelectSlice(p)}
                className="w-full text-left p-2.5 border border-slate-200 rounded-lg hover:bg-slate-50 text-xs flex justify-between items-center"
              >
                <span className="font-mono text-slate-800">{p.definition}</span>
                <span className="font-semibold text-slate-700">
                  {p.delta !== null ? `${p.delta >= 0 ? "+" : ""}${p.delta.toFixed(4)}` : "—"} (n=
                  {p.n})
                </span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
