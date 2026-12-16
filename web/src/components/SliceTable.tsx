import { useMemo, useState } from "react";
import { ArrowUpDown, Search, Shield } from "lucide-react";
import type { SliceClassification, SliceResult } from "../types/releasegate";

interface SliceTableProps {
  slices: SliceResult[];
  onSelectSlice: (slice: SliceResult) => void;
}

type SortKey = "definition" | "n" | "delta" | "p_adjusted" | "classification";

const BADGE_CLASSES: Record<SliceClassification, string> = {
  regression: "bg-red-100 text-red-800 border-red-200",
  suspected: "bg-amber-100 text-amber-800 border-amber-200",
  improvement: "bg-emerald-100 text-emerald-800 border-emerald-200",
  ok: "bg-slate-100 text-slate-700 border-slate-200",
};

export function SliceTable({ slices, onSelectSlice }: SliceTableProps) {
  const [query, setQuery] = useState("");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [sortKey, setSortKey] = useState<SortKey>("delta");
  const [asc, setAsc] = useState(true);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return slices
      .filter((s) => {
        if (statusFilter !== "all" && s.classification !== statusFilter) {
          return false;
        }
        if (!q) return true;
        return (
          s.definition.toLowerCase().includes(q) ||
          s.classification.toLowerCase().includes(q)
        );
      })
      .slice()
      .sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (av === null && bv === null) return 0;
        if (av === null) return 1;
        if (bv === null) return -1;
        const cmp = av < bv ? -1 : av > bv ? 1 : 0;
        return asc ? cmp : -cmp;
      });
  }, [slices, query, statusFilter, sortKey, asc]);

  function toggleSort(key: SortKey) {
    if (sortKey === key) {
      setAsc(!asc);
    } else {
      setSortKey(key);
      setAsc(true);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-3">
        <label className="relative flex-1 min-w-[220px]">
          <span className="sr-only">Filter slices by feature or status</span>
          <Search
            className="w-4 h-4 text-slate-400 absolute left-3 top-2.5"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter slices by feature or status..."
            aria-label="Filter slices by feature or status"
            className="w-full pl-9 pr-3 py-1.5 text-sm border border-slate-300 rounded-md bg-white focus:outline-none focus:ring-2 focus:ring-slate-900"
          />
        </label>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by classification"
          className="text-sm border border-slate-300 rounded-md px-2.5 py-1.5 bg-white"
        >
          <option value="all">All statuses ({slices.length})</option>
          <option value="regression">Regression</option>
          <option value="suspected">Suspected</option>
          <option value="improvement">Improvement</option>
          <option value="ok">OK</option>
        </select>
      </div>

      <div className="overflow-x-auto border border-slate-200 rounded-lg">
        <table className="w-full text-sm text-left border-collapse">
          <thead className="bg-slate-50 text-slate-700 border-b border-slate-200">
            <tr>
              <th className="py-2 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("definition")}
                  className="inline-flex items-center gap-1 font-semibold hover:text-slate-900"
                >
                  Slice <ArrowUpDown className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("n")}
                  className="inline-flex items-center gap-1 font-semibold hover:text-slate-900"
                >
                  n <ArrowUpDown className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2 px-3 text-right">Base</th>
              <th className="py-2 px-3 text-right">Cand</th>
              <th className="py-2 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("delta")}
                  className="inline-flex items-center gap-1 font-semibold hover:text-slate-900"
                >
                  Delta <ArrowUpDown className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("p_adjusted")}
                  className="inline-flex items-center gap-1 font-semibold hover:text-slate-900"
                >
                  p_adj <ArrowUpDown className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("classification")}
                  className="inline-flex items-center gap-1 font-semibold hover:text-slate-900"
                >
                  Status <ArrowUpDown className="w-3.5 h-3.5" aria-hidden="true" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 bg-white">
            {filtered.map((slc) => (
              <tr
                key={slc.id}
                tabIndex={0}
                onClick={() => onSelectSlice(slc)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onSelectSlice(slc);
                  }
                }}
                className="hover:bg-slate-50 cursor-pointer focus:outline-none focus:bg-slate-100"
              >
                <td className="py-2 px-3 font-mono text-xs text-slate-800">
                  <span className="inline-flex items-center gap-1.5">
                    {slc.protected && (
                      <Shield
                        className="w-3.5 h-3.5 text-indigo-600 shrink-0"
                        aria-label="Protected slice"
                      />
                    )}
                    {slc.definition}
                  </span>
                </td>
                <td className="py-2 px-3 text-right tabular-nums">
                  {slc.n.toLocaleString()}
                </td>
                <td className="py-2 px-3 text-right tabular-nums">
                  {slc.baseline !== null ? slc.baseline.toFixed(4) : "—"}
                </td>
                <td className="py-2 px-3 text-right tabular-nums">
                  {slc.candidate !== null ? slc.candidate.toFixed(4) : "—"}
                </td>
                <td
                  className={`py-2 px-3 text-right tabular-nums font-semibold ${
                    slc.delta !== null && slc.delta < 0
                      ? "text-red-700"
                      : "text-emerald-700"
                  }`}
                >
                  {slc.delta !== null
                    ? `${slc.delta >= 0 ? "+" : ""}${slc.delta.toFixed(4)}`
                    : "—"}
                </td>
                <td className="py-2 px-3 text-right tabular-nums">
                  {slc.p_adjusted.toExponential(2)}
                </td>
                <td className="py-2 px-3">
                  <span
                    className={`inline-block text-xs px-2 py-0.5 rounded border font-medium ${
                      BADGE_CLASSES[slc.classification]
                    }`}
                  >
                    {slc.classification}
                  </span>
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="py-6 text-center text-slate-500">
                  No slices match your current filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
