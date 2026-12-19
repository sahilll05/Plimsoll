import { useState } from "react";
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Copy,
  Download,
  Fingerprint,
  XCircle,
} from "lucide-react";
import type { ReportData, SliceResult } from "../types/plimsoll";
import { ForestPlot } from "./ForestPlot";
import { SliceDrawer } from "./SliceDrawer";
import { SliceTable } from "./SliceTable";

interface ReportViewProps {
  report: ReportData;
  exportsData: { reportMd: string; reportHtml: string } | null;
  onRequestExports: () => void;
}

function downloadText(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function CopyHash({ label, value }: { label: string; value: string }) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    await navigator.clipboard.writeText(value);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  }

  return (
    <div className="flex items-center justify-between gap-3 rounded-md bg-[#09090B] border border-[#27272A] px-3 py-2 min-w-0">
      <div className="min-w-0">
        <span className="font-mono-tabular text-[10px] uppercase tracking-[0.12em] text-[#71717A] block">
          {label}
        </span>
        <span className="font-mono-tabular text-xs text-[#D4D4D8] break-all">{value}</span>
      </div>
      <button
        type="button"
        onClick={() => void handleCopy()}
        aria-label={`Copy ${label}`}
        className="p-1.5 rounded border border-[#27272A] bg-[#141418] text-[#A1A1AA] hover:text-[#FAFAFA] hover:border-[#3F3F46] transition shrink-0 cursor-pointer"
      >
        {copied ? (
          <Check className="w-3.5 h-3.5 text-[#22C55E]" aria-hidden="true" />
        ) : (
          <Copy className="w-3.5 h-3.5" aria-hidden="true" />
        )}
      </button>
    </div>
  );
}

export function ReportView({ report, exportsData, onRequestExports }: ReportViewProps) {
  const [selectedSlice, setSelectedSlice] = useState<SliceResult | null>(null);
  const [copied, setCopied] = useState(false);

  const bannerConfig = {
    PASS: {
      panel: "border-[#14532D] bg-[#0B140E]",
      bar: "bg-[#22C55E]",
      text: "text-[#4ADE80]",
      dot: "bg-[#22C55E] text-[#22C55E]",
      Icon: CheckCircle2,
    },
    WARN: {
      panel: "border-[#78350F] bg-[#151109]",
      bar: "bg-[#F59E0B]",
      text: "text-[#FCD34D]",
      dot: "bg-[#F59E0B] text-[#F59E0B]",
      Icon: AlertTriangle,
    },
    FAIL: {
      panel: "border-[#7F1D1D] bg-[#170B0D]",
      bar: "bg-[#EF4444]",
      text: "text-[#FCA5A5]",
      dot: "bg-[#EF4444] text-[#EF4444]",
      Icon: XCircle,
    },
  }[report.verdict];

  const VerdictIcon = bannerConfig.Icon;

  async function copyPrComment() {
    if (!exportsData?.reportMd) {
      onRequestExports();
      return;
    }
    await navigator.clipboard.writeText(exportsData.reportMd);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <div className="space-y-6">
      <div
        role="status"
        aria-live="polite"
        data-testid="verdict-banner"
        className={`relative overflow-hidden rounded-lg border p-5 sm:p-6 flex flex-wrap items-center justify-between gap-4 ${bannerConfig.panel}`}
      >
        <span className={`absolute left-0 top-0 bottom-0 w-1.5 ${bannerConfig.bar}`} aria-hidden="true" />
        <div className="flex items-start gap-3.5 pl-2">
          <VerdictIcon className={`w-7 h-7 shrink-0 mt-0.5 ${bannerConfig.text}`} aria-hidden="true" />
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <h2 className={`font-display text-2xl font-bold tracking-tight ${bannerConfig.text}`}>
                Verdict: {report.verdict}
              </h2>
              <span className="relative inline-flex w-2 h-2 rounded-full live-dot">
                <span className={`w-2 h-2 rounded-full ${bannerConfig.dot}`} />
              </span>
            </div>
            <p className="text-sm text-[#D4D4D8] mt-1 max-w-2xl leading-relaxed">{report.summary}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pl-2">
          <button
            type="button"
            onClick={() =>
              downloadText("report.json", JSON.stringify(report, null, 2), "application/json")
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-md bg-[#111114] border border-[#27272A] text-[#FAFAFA] hover:border-[#3F3F46] hover:bg-[#18181B] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#A1A1AA]" aria-hidden="true" /> JSON
          </button>
          <button
            type="button"
            onClick={() => {
              if (!exportsData?.reportMd) {
                onRequestExports();
              } else {
                downloadText("report.md", exportsData.reportMd, "text/markdown");
              }
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-md bg-[#111114] border border-[#27272A] text-[#FAFAFA] hover:border-[#3F3F46] hover:bg-[#18181B] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#A1A1AA]" aria-hidden="true" /> Markdown
          </button>
          <button
            type="button"
            onClick={() => {
              if (!exportsData?.reportHtml) {
                onRequestExports();
              } else {
                downloadText("report.html", exportsData.reportHtml, "text/html");
              }
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-md bg-[#111114] border border-[#27272A] text-[#FAFAFA] hover:border-[#3F3F46] hover:bg-[#18181B] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#A1A1AA]" aria-hidden="true" /> HTML
          </button>
          <button
            type="button"
            onClick={() => void copyPrComment()}
            className="btn-primary inline-flex items-center gap-1.5 px-3.5 py-2 text-xs rounded-md cursor-pointer"
          >
            {copied ? (
              <Check className="w-3.5 h-3.5" aria-hidden="true" />
            ) : (
              <Copy className="w-3.5 h-3.5" aria-hidden="true" />
            )}
            {copied ? "Copied PR Comment" : "Copy PR Comment"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {[
          { label: "Metric", value: report.overall.metric, tone: "text-[#FAFAFA]" },
          {
            label: "Baseline",
            value: report.overall.baseline !== null ? report.overall.baseline.toFixed(4) : "—",
            tone: "text-[#A1A1AA]",
          },
          {
            label: "Candidate",
            value: report.overall.candidate !== null ? report.overall.candidate.toFixed(4) : "—",
            tone: "text-[#FAFAFA]",
          },
          {
            label: "Overall Delta",
            value:
              report.overall.delta !== null
                ? `${report.overall.delta >= 0 ? "+" : ""}${report.overall.delta.toFixed(4)}`
                : "—",
            tone:
              report.overall.delta !== null && report.overall.delta < 0
                ? "text-[#F87171]"
                : "text-[#4ADE80]",
          },
          {
            label: "Rows Evaluated",
            value: report.overall.n.toLocaleString(),
            tone: "text-[#FAFAFA]",
          },
        ].map((kpi) => (
          <div key={kpi.label} className="hull-panel p-4">
            <div className="font-mono-tabular text-[10px] uppercase tracking-[0.14em] text-[#71717A]">
              {kpi.label}
            </div>
            <div className={`font-mono-tabular text-lg font-semibold mt-1.5 ${kpi.tone}`}>
              {kpi.value}
            </div>
          </div>
        ))}
      </div>

      <section className="hull-panel p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#FAFAFA]">Policy Rules</h3>
          <span className="font-mono-tabular text-[11px] text-[#71717A]">
            {report.rules.length} evaluated
          </span>
        </div>
        <div className="overflow-x-auto rounded-lg border border-[#27272A] bg-[#09090B]">
          <table className="w-full text-sm text-left border-collapse">
            <thead className="bg-[#141418] text-[#A1A1AA] border-b border-[#27272A] font-mono-tabular text-[11px] uppercase tracking-[0.08em]">
              <tr>
                <th className="py-2.5 px-3">Rule</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E1E22]">
              {report.rules.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#FAFAFA]">{r.id}</td>
                  <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#71717A]">{r.type}</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`inline-block font-mono-tabular text-[10px] font-semibold uppercase tracking-[0.08em] px-2 py-0.5 rounded border ${
                        r.status === "fail"
                          ? "bg-[#1C0F11] text-[#FCA5A5] border-[#7F1D1D]"
                          : r.status === "warn"
                            ? "bg-[#1A150B] text-[#FCD34D] border-[#78350F]"
                            : "bg-[#0D1912] text-[#4ADE80] border-[#14532D]"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-xs text-[#D4D4D8]">{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="hull-panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#FAFAFA]">
            Forest Plot (Top 15 Slices)
          </h3>
          <span className="font-mono-tabular text-[11px] text-[#71717A]">
            BH-FDR adjusted evaluation
          </span>
        </div>
        <ForestPlot slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      <section className="hull-panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#FAFAFA]">
            Discovered Slices ({report.slices.length})
          </h3>
          <span className="font-mono-tabular text-[11px] text-[#71717A]">
            Click any row for McNemar &amp; parent drilldown
          </span>
        </div>
        <SliceTable slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      {report.data_quality.warnings.length > 0 && (
        <section className="rounded-lg border border-[#78350F] bg-[#151109] p-5 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#FCD34D] flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" aria-hidden="true" />
            Data Quality Warnings
          </h3>
          <ul className="list-disc pl-5 text-sm text-[#FDE68A] space-y-1">
            {report.data_quality.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="hull-panel p-5">
        <details>
          <summary className="cursor-pointer font-display text-sm font-semibold text-[#FAFAFA] select-none">
            Effective Policy (Canonical JSON)
          </summary>
          <pre className="mt-3 p-4 bg-[#09090B] border border-[#27272A] text-[#D4D4D8] rounded-md font-mono-tabular text-xs overflow-x-auto leading-relaxed">
            {JSON.stringify(report.effective_policy, null, 2)}
          </pre>
        </details>
      </section>

      <div className="hull-panel p-5 space-y-3" aria-label="Audit and reproducibility hashes">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="inline-flex items-center gap-2 font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-[#F97316]">
            <Fingerprint className="w-4 h-4" aria-hidden="true" />
            Audit &amp; Reproducibility Seal
          </span>
          <span className="font-mono-tabular text-[11px] text-[#71717A]">
            Plimsoll v{report.meta.tool_version} · seed {report.meta.random_seed}
          </span>
        </div>
        <div className="grid md:grid-cols-2 gap-3">
          <CopyHash label="Data SHA-256" value={report.meta.data_hash} />
          <CopyHash label="Policy SHA-256" value={report.meta.policy_hash} />
        </div>
      </div>

      <SliceDrawer
        slice={selectedSlice}
        allSlices={report.slices}
        onClose={() => setSelectedSlice(null)}
        onSelectSlice={setSelectedSlice}
      />
    </div>
  );
}
