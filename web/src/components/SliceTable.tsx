import { useMemo, useState } from "react";
import { ArrowUpDown, Search, Shield } from "lucide-react";
import type { SliceClassification, SliceResult } from "../types/plimsoll";

interface SliceTableProps {
  slices: SliceResult[];
  onSelectSlice: (slice: SliceResult) => void;
}

type SortKey = "definition" | "n" | "delta" | "p_adjusted" | "classification";

const BADGE_CLASSES: Record<SliceClassification, string> = {
  regression: "bg-[#FB7185]/12 text-[#FDA4AF] border-[#FB7185]/35",
  suspected: "bg-[#F5B942]/12 text-[#FCD34D] border-[#F5B942]/35",
  improvement: "bg-[#2DD4BF]/12 text-[#5EEAD4] border-[#2DD4BF]/35",
  ok: "bg-[rgba(148,184,218,0.1)] text-[#9BB0C5] border-[rgba(148,184,218,0.22)]",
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
            className="w-4 h-4 text-[#6E839B] absolute left-3 top-2.5"
            aria-hidden="true"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter slices by feature or status…"
            aria-label="Filter slices by feature or status"
            className="w-full pl-9 pr-3 py-2 text-sm border border-[rgba(148,184,218,0.18)] rounded-lg bg-[#080D14] text-[#E9F0F6] placeholder:text-[#6E839B] focus:outline-none focus:border-signal/70 focus:ring-2 focus:ring-signal/20 transition"
          />
        </label>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by classification"
          className="text-sm border border-[rgba(148,184,218,0.18)] rounded-lg px-3 py-2 bg-[#080D14] text-[#E9F0F6] focus:outline-none focus:border-signal/70"
        >
          <option value="all">All statuses ({slices.length})</option>
          <option value="regression">Regression</option>
          <option value="suspected">Suspected</option>
          <option value="improvement">Improvement</option>
          <option value="ok">OK</option>
        </select>
      </div>

      <div className="overflow-x-auto border border-[rgba(148,184,218,0.14)] rounded-lg bg-[#080D14]">
        <table className="w-full text-sm text-left border-collapse">
          <thead className="bg-[#0E1622] text-[#9BB0C5] border-b border-[rgba(148,184,218,0.16)] font-mono-tabular text-[11px] uppercase tracking-[0.08em]">
            <tr>
              <th className="py-2.5 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("definition")}
                  className="inline-flex items-center gap-1 hover:text-[#E9F0F6] cursor-pointer"
                >
                  Slice <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("n")}
                  className="inline-flex items-center gap-1 hover:text-[#E9F0F6] cursor-pointer"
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
                  className="inline-flex items-center gap-1 hover:text-[#E9F0F6] cursor-pointer"
                >
                  Delta <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3 text-right">
                <button
                  type="button"
                  onClick={() => toggleSort("p_adjusted")}
                  className="inline-flex items-center gap-1 hover:text-[#E9F0F6] cursor-pointer"
                >
                  p_adj <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
              <th className="py-2.5 px-3">
                <button
                  type="button"
                  onClick={() => toggleSort("classification")}
                  className="inline-flex items-center gap-1 hover:text-[#E9F0F6] cursor-pointer"
                >
                  Status <ArrowUpDown className="w-3 h-3" aria-hidden="true" />
                </button>
              </th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[rgba(148,184,218,0.08)]">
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
                className="hover:bg-[#111B29] cursor-pointer transition-colors focus:outline-none focus:bg-[#142031]"
              >
                <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#E9F0F6]">
                  <span className="inline-flex items-center gap-1.5">
                    {slc.protected && (
                      <Shield
                        className="w-3.5 h-3.5 text-brass shrink-0"
                        aria-label="Protected slice"
                      />
                    )}
                    {slc.definition}
                  </span>
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#9BB0C5]">
                  {slc.n.toLocaleString()}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#9BB0C5]">
                  {slc.baseline !== null ? slc.baseline.toFixed(4) : "—"}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#E9F0F6]">
                  {slc.candidate !== null ? slc.candidate.toFixed(4) : "—"}
                </td>
                <td
                  className={`py-2.5 px-3 text-right font-mono-tabular text-xs font-semibold ${
                    slc.delta !== null && slc.delta < 0 ? "text-[#FDA4AF]" : "text-[#5EEAD4]"
                  }`}
                >
                  {slc.delta !== null
                    ? `${slc.delta >= 0 ? "+" : ""}${slc.delta.toFixed(4)}`
                    : "—"}
                </td>
                <td className="py-2.5 px-3 text-right font-mono-tabular text-xs text-[#9BB0C5]">
                  {slc.p_adjusted.toExponential(2)}
                </td>
                <td className="py-2.5 px-3">
                  <span
                    className={`inline-block font-mono-tabular text-[11px] uppercase tracking-[0.06em] px-2 py-0.5 rounded-full border font-medium ${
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
                <td colSpan={7} className="py-8 text-center text-sm text-[#6E839B]">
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
