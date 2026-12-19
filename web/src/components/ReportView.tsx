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
    <div className="flex items-center justify-between gap-3 rounded-lg bg-[#070B11] border border-[rgba(148,184,218,0.12)] px-3 py-2 min-w-0">
      <div className="min-w-0">
        <span className="font-mono-tabular text-[10px] uppercase tracking-[0.12em] text-[#6E839B] block">
          {label}
        </span>
        <span className="font-mono-tabular text-xs text-[#CBD7E4] break-all">{value}</span>
      </div>
      <button
        type="button"
        onClick={() => void handleCopy()}
        aria-label={`Copy ${label}`}
        className="p-1.5 rounded-md border border-[rgba(148,184,218,0.16)] text-[#9BB0C5] hover:text-[#E9F0F6] hover:bg-[#141E2C] transition shrink-0 cursor-pointer"
      >
        {copied ? (
          <Check className="w-3.5 h-3.5 text-pass" aria-hidden="true" />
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
      panel: "border-[#2DD4BF]/40 bg-gradient-to-r from-[#2DD4BF]/[0.12] via-[#0E1823]/95 to-[#0C131D]/95",
      bar: "bg-[#2DD4BF]",
      text: "text-[#5EEAD4]",
      dot: "bg-[#2DD4BF] text-[#2DD4BF]",
      Icon: CheckCircle2,
    },
    WARN: {
      panel: "border-[#F5B942]/40 bg-gradient-to-r from-[#F5B942]/[0.12] via-[#0E1823]/95 to-[#0C131D]/95",
      bar: "bg-[#F5B942]",
      text: "text-[#FCD34D]",
      dot: "bg-[#F5B942] text-[#F5B942]",
      Icon: AlertTriangle,
    },
    FAIL: {
      panel: "border-[#FB7185]/45 bg-gradient-to-r from-[#FB7185]/[0.13] via-[#13121B]/95 to-[#0C131D]/95",
      bar: "bg-[#FB7185]",
      text: "text-[#FDA4AF]",
      dot: "bg-[#FB7185] text-[#FB7185]",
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
      {/* Verdict banner */}
      <div
        role="status"
        aria-live="polite"
        data-testid="verdict-banner"
        className={`relative overflow-hidden rounded-xl border p-5 sm:p-6 flex flex-wrap items-center justify-between gap-4 ${bannerConfig.panel}`}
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
            <p className="text-sm text-[#CBD7E4] mt-1 max-w-2xl leading-relaxed">{report.summary}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2 pl-2">
          <button
            type="button"
            onClick={() =>
              downloadText("report.json", JSON.stringify(report, null, 2), "application/json")
            }
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg bg-[#0B121B] border border-[rgba(148,184,218,0.22)] text-[#E9F0F6] hover:border-signal/50 hover:bg-[#142030] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-signal" aria-hidden="true" /> JSON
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
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg bg-[#0B121B] border border-[rgba(148,184,218,0.22)] text-[#E9F0F6] hover:border-signal/50 hover:bg-[#142030] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-signal" aria-hidden="true" /> Markdown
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
            className="inline-flex items-center gap-1.5 px-3 py-2 text-xs font-medium rounded-lg bg-[#0B121B] border border-[rgba(148,184,218,0.22)] text-[#E9F0F6] hover:border-signal/50 hover:bg-[#142030] transition cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-signal" aria-hidden="true" /> HTML
          </button>
          <button
            type="button"
            onClick={() => void copyPrComment()}
            className="btn-signal inline-flex items-center gap-1.5 px-3.5 py-2 text-xs rounded-lg cursor-pointer"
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

      {/* KPI telemetry strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {[
          { label: "Metric", value: report.overall.metric, tone: "text-[#E9F0F6]" },
          {
            label: "Baseline",
            value: report.overall.baseline !== null ? report.overall.baseline.toFixed(4) : "—",
            tone: "text-[#9BB0C5]",
          },
          {
            label: "Candidate",
            value: report.overall.candidate !== null ? report.overall.candidate.toFixed(4) : "—",
            tone: "text-[#E9F0F6]",
          },
          {
            label: "Overall Delta",
            value:
              report.overall.delta !== null
                ? `${report.overall.delta >= 0 ? "+" : ""}${report.overall.delta.toFixed(4)}`
                : "—",
            tone:
              report.overall.delta !== null && report.overall.delta < 0
                ? "text-[#FDA4AF]"
                : "text-[#5EEAD4]",
          },
          {
            label: "Rows Evaluated",
            value: report.overall.n.toLocaleString(),
            tone: "text-signal-bright",
          },
        ].map((kpi) => (
          <div key={kpi.label} className="hull-panel p-4">
            <div className="font-mono-tabular text-[10px] uppercase tracking-[0.14em] text-[#6E839B]">
              {kpi.label}
            </div>
            <div className={`font-mono-tabular text-lg font-semibold mt-1.5 ${kpi.tone}`}>
              {kpi.value}
            </div>
          </div>
        ))}
      </div>

      {/* Policy rules */}
      <section className="hull-panel p-5 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#E9F0F6]">Policy Rules</h3>
          <span className="font-mono-tabular text-[11px] text-[#6E839B]">
            {report.rules.length} evaluated
          </span>
        </div>
        <div className="overflow-x-auto rounded-lg border border-[rgba(148,184,218,0.12)] bg-[#080D14]">
          <table className="w-full text-sm text-left border-collapse">
            <thead className="bg-[#0E1622] text-[#9BB0C5] border-b border-[rgba(148,184,218,0.14)] font-mono-tabular text-[11px] uppercase tracking-[0.08em]">
              <tr>
                <th className="py-2.5 px-3">Rule</th>
                <th className="py-2.5 px-3">Type</th>
                <th className="py-2.5 px-3">Status</th>
                <th className="py-2.5 px-3">Evidence</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[rgba(148,184,218,0.08)]">
              {report.rules.map((r) => (
                <tr key={r.id}>
                  <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#E9F0F6]">{r.id}</td>
                  <td className="py-2.5 px-3 font-mono-tabular text-xs text-[#6E839B]">{r.type}</td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`inline-block font-mono-tabular text-[10px] font-semibold uppercase tracking-[0.08em] px-2 py-0.5 rounded-full border ${
                        r.status === "fail"
                          ? "bg-[#FB7185]/12 text-[#FDA4AF] border-[#FB7185]/35"
                          : r.status === "warn"
                            ? "bg-[#F5B942]/12 text-[#FCD34D] border-[#F5B942]/35"
                            : "bg-[#2DD4BF]/12 text-[#5EEAD4] border-[#2DD4BF]/35"
                      }`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 text-xs text-[#CBD7E4]">{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Forest plot */}
      <section className="hull-panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#E9F0F6]">
            Forest Plot (Top 15 Slices)
          </h3>
          <span className="font-mono-tabular text-[11px] text-[#6E839B]">
            BH-FDR adjusted evaluation
          </span>
        </div>
        <ForestPlot slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      {/* Slice table */}
      <section className="hull-panel p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="font-display text-lg font-semibold text-[#E9F0F6]">
            Discovered Slices ({report.slices.length})
          </h3>
          <span className="font-mono-tabular text-[11px] text-[#6E839B]">
            Click any row for McNemar &amp; parent drilldown
          </span>
        </div>
        <SliceTable slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      {/* Data quality warnings */}
      {report.data_quality.warnings.length > 0 && (
        <section className="rounded-xl border border-[#F5B942]/35 bg-[#F5B942]/[0.07] p-5 space-y-2">
          <h3 className="font-display text-sm font-semibold text-[#FCD34D] flex items-center gap-2">
            <AlertTriangle className="w-4 h-4" aria-hidden="true" />
            Data Quality Warnings
          </h3>
          <ul className="list-disc pl-5 text-sm text-[#EED9A4] space-y-1">
            {report.data_quality.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Effective policy */}
      <section className="hull-panel p-5">
        <details>
          <summary className="cursor-pointer font-display text-sm font-semibold text-[#E9F0F6] select-none">
            Effective Policy (Canonical JSON)
          </summary>
          <pre className="mt-3 p-4 bg-[#060A10] border border-[rgba(148,184,218,0.14)] text-[#CBD7E4] rounded-lg font-mono-tabular text-xs overflow-x-auto leading-relaxed">
            {JSON.stringify(report.effective_policy, null, 2)}
          </pre>
        </details>
      </section>

      {/* Audit hashes (div, not second <footer> landmark) */}
      <div className="hull-panel p-5 space-y-3" aria-label="Audit and reproducibility hashes">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="inline-flex items-center gap-2 font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-signal">
            <Fingerprint className="w-4 h-4" aria-hidden="true" />
            Audit &amp; Reproducibility Seal
          </span>
          <span className="font-mono-tabular text-[11px] text-[#6E839B]">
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
