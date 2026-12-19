import { useMemo, useState } from "react";
import { ArrowUpDown, Search, Shield } from "lucide-react";
import type { SliceClassification, SliceResult } from "../types/plimsoll";

interface SliceTableProps {
  slices: SliceResult[];
  onSelectSlice: (slice: SliceResult) => void;
}

type SortKey = "definition" | "n" | "delta" | "p_adjusted" | "classification";

const BADGE_CLASSES: Record<SliceClassification, string> = {
  regression: "bg-[#1C0F11] text-[#FCA5A5] border-[#7F1D1D]",
  suspected: "bg-[#1A150B] text-[#FCD34D] border-[#78350F]",
  improvement: "bg-[#0D1912] text-[#4ADE80] border-[#14532D]",
  ok: "bg-[#18181B] text-[#A1A1AA] border-[#27272A]",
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
            className="w-4 h-4 text-[#71717A] absolute left-3 top-2.5"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter slices by feature or status…"
            aria-label="Filter slices by feature or status"
            className="w-full pl-9 pr-3 py-2 text-sm border border-[#27272A] rounded-md bg-[#09090B] text-[#FAFAFA] placeholder:text-[#71717A] focus:outline-none focus:border-[#52525B]"
          />
        </label>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by classification"
          className="text-sm border border-[#27272A] rounded-md px-3 py-2 bg-[#09090B] text-[#FAFAFA] focus:outline-none focus:border-[#52525B]"
        >
          <option value="all">All statuses ({slices.length})</option>
          <option value="regression">Regression</option>
          <option value="suspected">Suspected</option>
          <option value="improvement">Improvement</option>
          <option value="ok">OK</option>
        </select>
      </div>

      <div className="overflow-x-auto border border-[#27272A] rounded-lg bg-[#09090B]">
        <table className="w-full text-sm text-left border-collapse">
          <thead className="bg-[#141418] text-[#A1A1AA] border-b border-[#27272A] font-mono-tabular text-[11px] uppercase tracking-[0.08em]">
            <tr>
              <th className="py-2.5 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("definition")}
                  className="inline-flex items-center gap-1 hover:text-[#FAFAFA] cursor-pointer"
                >
                  Slice <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("n")}
                  className="inline-flex items-center gap-1 hover:text-[#FAFAFA] cursor-pointer"
                >
                  n <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3 text-right">Base</th>
              <th className="py-2.5 px-3 text-right">Cand</th>
              <th className="py-2.5 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("delta")}
                  className="inline-flex items-center gap-1 hover:text-[#FAFAFA] cursor-pointer"
                >
                  Delta <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("p_adjusted")}
                  className="inline-flex items-center gap-1 hover:text-[#FAFAFA] cursor-pointer"
                >
                  p_adj <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("classification")}
                  className="inline-flex items-center gap-1 hover:text-[#FAFAFA] cursor-pointer"
                >
                  Status <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1E1E22]">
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
                className="hover:bg-[#141418] cursor-pointer transition-colors focus:outline-none focus:bg-[#18181B]"
              >
                <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#FAFAFA]">
                  <span className="inline-flex items-center gap-1.5">
                    {slc.protected && (
                      <Shield
                        className="w-3.5 h-3.5 text-[#F59E0B] shrink-0"
                        aria-label="Protected slice"
                      />
                    )}
                    {slc.definition}
                  </span>
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#A1A1AA]">
                  {slc.n.toLocaleString()}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#A1A1AA]">
                  {slc.baseline !== null ? slc.baseline.toFixed(4) : "—"}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#FAFAFA]">
                  {slc.candidate !== null ? slc.candidate.toFixed(4) : "—"}
                </td>
                <td
                  className={`py-2.5 px-3 text-right font-mono-tabular text-xs font-semibold ${
                    slc.delta !== null && slc.delta < 0 ? "text-[#F87171]" : "text-[#4ADE80]"
                  }`}
                >
                  {slc.delta !== null
                    ? `${slc.delta >= 0 ? "+" : ""}${slc.delta.toFixed(4)}`
                    : "—"}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#A1A1AA]">
                  {slc.p_adjusted.toExponential(2)}
                </td>
                <td className="py-2.5 px-3">
                  <span
                    className={`inline-block font-mono-tabular text-[11px] uppercase tracking-[0.06em] px-2 py-0.5 rounded border font-medium ${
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
                <td colSpan={7} className="py-8 text-center text-sm text-[#71717A]">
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
