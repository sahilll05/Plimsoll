import { useState } from "react";
import { AlertTriangle, CheckCircle2, Copy, Download, XCircle } from "lucide-react";
import type { ReportData, SliceResult } from "../types/releasegate";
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

export function ReportView({ report, exportsData, onRequestExports }: ReportViewProps) {
  const [selectedSlice, setSelectedSlice] = useState<SliceResult | null>(null);
  const [copied, setCopied] = useState(false);

  const bannerConfig = {
    PASS: {
      bg: "bg-emerald-50 border-emerald-500 text-emerald-900",
      Icon: CheckCircle2,
    },
    WARN: {
      bg: "bg-amber-50 border-amber-500 text-amber-900",
      Icon: AlertTriangle,
    },
    FAIL: {
      bg: "bg-red-50 border-red-500 text-red-900",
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
        className={`border-l-4 rounded-lg p-4 flex flex-wrap items-center justify-between gap-4 ${bannerConfig.bg}`}
      >
        <div className="flex items-start gap-3">
          <VerdictIcon className="w-6 h-6 shrink-0 mt-0.5" aria-hidden="true" />
          <div>
            <h2 className="text-lg font-bold">Verdict: {report.verdict}</h2>
            <p className="text-sm mt-0.5">{report.summary}</p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() =>
              downloadText("report.json", JSON.stringify(report, null, 2), "application/json")
            }
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-white border border-slate-300 text-slate-800 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" aria-hidden="true" /> JSON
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
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-white border border-slate-300 text-slate-800 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" aria-hidden="true" /> Markdown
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
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-white border border-slate-300 text-slate-800 hover:bg-slate-50"
          >
            <Download className="w-3.5 h-3.5" aria-hidden="true" /> HTML
          </button>
          <button
            type="button"
            onClick={copyPrComment}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-md bg-slate-900 text-white hover:bg-slate-800"
          >
            <Copy className="w-3.5 h-3.5" aria-hidden="true" />
            {copied ? "Copied PR Comment!" : "Copy PR Comment"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        <div className="bg-white border border-slate-200 rounded-lg p-3">
          <div className="text-xs text-slate-500">Metric</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5">{report.overall.metric}</div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-3">
          <div className="text-xs text-slate-500">Baseline</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5 tabular-nums">
            {report.overall.baseline !== null ? report.overall.baseline.toFixed(4) : "—"}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-3">
          <div className="text-xs text-slate-500">Candidate</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5 tabular-nums">
            {report.overall.candidate !== null ? report.overall.candidate.toFixed(4) : "—"}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-3">
          <div className="text-xs text-slate-500">Overall Delta</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5 tabular-nums">
            {report.overall.delta !== null
              ? `${report.overall.delta >= 0 ? "+" : ""}${report.overall.delta.toFixed(4)}`
              : "—"}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-lg p-3">
          <div className="text-xs text-slate-500">Rows Evaluated</div>
          <div className="text-lg font-bold text-slate-900 mt-0.5 tabular-nums">
            {report.overall.n.toLocaleString()}
          </div>
        </div>
      </div>

      <section className="bg-white border border-slate-200 rounded-lg p-4">
        <h3 className="text-base font-semibold text-slate-900 mb-3">Policy Rules</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 text-slate-600 border-b border-slate-200">
              <tr>
                <th className="py-2 px-3">Rule</th>
                <th className="py-2 px-3">Type</th>
                <th className="py-2 px-3">Status</th>
                <th className="py-2 px-3">Message</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {report.rules.map((r) => (
                <tr key={r.id}>
                  <td className="py-2 px-3 font-mono text-xs">{r.id}</td>
                  <td className="py-2 px-3 font-mono text-xs text-slate-600">{r.type}</td>
                  <td className="py-2 px-3 font-semibold uppercase text-xs">
                    <span
                      className={
                        r.status === "fail"
                          ? "text-red-700"
                          : r.status === "warn"
                            ? "text-amber-700"
                            : "text-emerald-700"
                      }
                    >
                      {r.status}
                    </span>
                  </td>
                  <td className="py-2 px-3 text-slate-700">{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="bg-white border border-slate-200 rounded-lg p-4">
        <h3 className="text-base font-semibold text-slate-900 mb-2">
          Forest Plot (Top 15 Slices)
        </h3>
        <ForestPlot slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      <section className="bg-white border border-slate-200 rounded-lg p-4">
        <h3 className="text-base font-semibold text-slate-900 mb-3">
          Slices ({report.slices.length}) — click any row for details
        </h3>
        <SliceTable slices={report.slices} onSelectSlice={setSelectedSlice} />
      </section>

      {report.data_quality.warnings.length > 0 && (
        <section className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          <h3 className="text-sm font-semibold text-amber-900 mb-1">Data Quality Warnings</h3>
          <ul className="list-disc pl-5 text-sm text-amber-800 space-y-1">
            {report.data_quality.warnings.map((w, i) => (
              <li key={i}>{w}</li>
            ))}
          </ul>
        </section>
      )}

      <section className="bg-white border border-slate-200 rounded-lg p-4">
        <details>
          <summary className="cursor-pointer text-sm font-semibold text-slate-800">
            Effective Policy (JSON)
          </summary>
          <pre className="mt-3 p-3 bg-slate-900 text-slate-100 rounded-md text-xs overflow-x-auto">
            {JSON.stringify(report.effective_policy, null, 2)}
          </pre>
        </details>
      </section>

      <footer className="text-xs text-slate-500 flex flex-wrap gap-x-4 gap-y-1">
        <span>ReleaseGate v{report.meta.tool_version}</span>
        <span>data: {report.meta.data_hash}</span>
        <span>policy: {report.meta.policy_hash}</span>
        <span>seed: {report.meta.random_seed}</span>
      </footer>

      <SliceDrawer
        slice={selectedSlice}
        allSlices={report.slices}
        onClose={() => setSelectedSlice(null)}
        onSelectSlice={setSelectedSlice}
      />
    </div>
  );
}
