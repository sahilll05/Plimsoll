import { useEffect, useRef, useState } from "react";
import {
  FileSpreadsheet,
  Lock,
  Play,
  ShieldCheck,
  Square,
  Upload,
} from "lucide-react";
import { DocsView } from "./components/DocsView";
import { BUNDLED_EXAMPLES, type BundledExample, ExamplesView } from "./components/ExamplesView";
import { ReportView } from "./components/ReportView";
import type {
  ReportData,
  WorkerInMessage,
  WorkerOutMessage,
} from "./types/releasegate";
import {
  applyColumnMappingToYaml,
  type ColumnGuess,
  type CsvPreview,
  guessColumnMapping,
  LENIENT_POLICY_TEMPLATE,
  MAX_CELLS,
  MAX_FILE_BYTES,
  NO_LABEL_POLICY_TEMPLATE,
  previewCsvBytes,
  STRICT_POLICY_TEMPLATE,
} from "./utils/csvPreview";

type ActiveTab = "run" | "report" | "examples" | "docs";

export function App() {
  const [tab, setTab] = useState<ActiveTab>("run");
  const [workerReady, setWorkerReady] = useState(false);
  const [pyVersion, setPyVersion] = useState<string | null>(null);
  const [progress, setProgress] = useState<{ stage: string; pct: number } | null>({
    stage: "initializing Pyodide runtime",
    pct: 0,
  });
  const [running, setRunning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [fileName, setFileName] = useState<string | null>(null);
  const [csvBytes, setCsvBytes] = useState<ArrayBuffer | null>(null);
  const [csvPreview, setCsvPreview] = useState<CsvPreview | null>(null);
  const [mapping, setMapping] = useState<ColumnGuess | null>(null);

  const [policyYaml, setPolicyYaml] = useState(STRICT_POLICY_TEMPLATE);
  const [policyValid, setPolicyValid] = useState<{ valid: boolean; error?: string }>({
    valid: true,
  });
  const [bootstrapResamples, setBootstrapResamples] = useState(1000);

  const [report, setReport] = useState<ReportData | null>(null);
  const [exportsData, setExportsData] = useState<{
    reportMd: string;
    reportHtml: string;
  } | null>(null);

  const workerRef = useRef<Worker | null>(null);
  const pendingRunRef = useRef<{ bytes: ArrayBuffer; yaml: string } | null>(null);

  function sendToWorker(msg: WorkerInMessage, transfer?: Transferable[]) {
    if (!workerRef.current) return;
    if (transfer && transfer.length > 0) {
      workerRef.current.postMessage(msg, transfer);
    } else {
      workerRef.current.postMessage(msg);
    }
  }

  useEffect(() => {
    const worker = new Worker(new URL("./workers/pyodide.worker.ts", import.meta.url), {
      type: "module",
    });
    workerRef.current = worker;

    const base = import.meta.env.BASE_URL || "/";
    const wheelUrl = new URL(
      `${base}wheels/releasegate-0.1.0-py3-none-any.whl`,
      window.location.origin
    ).toString();

    worker.onmessage = (event: MessageEvent<WorkerOutMessage>) => {
      const msg = event.data;
      if (msg.type === "READY") {
        setWorkerReady(true);
        setPyVersion(msg.version);
        setProgress(null);
        if (pendingRunRef.current) {
          const queued = pendingRunRef.current;
          pendingRunRef.current = null;
          startWorkerRun(queued.bytes, queued.yaml);
        }
      } else if (msg.type === "PROGRESS") {
        setProgress({ stage: msg.stage, pct: msg.pct });
      } else if (msg.type === "POLICY_STATUS") {
        setPolicyValid({ valid: msg.valid, error: msg.error });
      } else if (msg.type === "RESULT") {
        const parsed = JSON.parse(msg.reportJson) as ReportData;
        setReport(parsed);
        setExportsData(null);
        setRunning(false);
        setProgress(null);
        setErrorMsg(null);
        setTab("report");
        worker.postMessage({ type: "EXPORT" } satisfies WorkerInMessage);
      } else if (msg.type === "EXPORTS") {
        setExportsData({ reportMd: msg.reportMd, reportHtml: msg.reportHtml });
      } else if (msg.type === "ERROR") {
        setRunning(false);
        setProgress(null);
        setErrorMsg(msg.message);
      }
    };

    worker.postMessage({ type: "INIT", wheelUrl } satisfies WorkerInMessage);
    return () => {
      worker.terminate();
      workerRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!workerReady) return;
    const handle = setTimeout(() => {
      sendToWorker({ type: "VALIDATE_POLICY", policyYaml });
    }, 300);
    return () => clearTimeout(handle);
  }, [policyYaml, workerReady]);

  function startWorkerRun(bytes: ArrayBuffer, yamlText: string) {
    setErrorMsg(null);
    setRunning(true);
    setProgress({ stage: "starting", pct: 5 });
    const copy = bytes.slice(0);
    sendToWorker(
      {
        type: "RUN",
        csvBytes: copy,
        policyYaml: yamlText,
        options: { bootstrapResamples, maxCells: MAX_CELLS },
      },
      [copy]
    );
  }

  function handleCsvBuffer(name: string, buffer: ArrayBuffer) {
    setErrorMsg(null);
    if (buffer.byteLength > MAX_FILE_BYTES) {
      setErrorMsg(
        `File '${name}' (${(buffer.byteLength / (1024 * 1024)).toFixed(1)} MB) exceeds the 100 MB browser limit. Use the CLI: pip install releasegate[cli] && releasegate check --data "${name}" --policy policy.yaml`
      );
      return;
    }
    const preview = previewCsvBytes(buffer);
    if (preview.estimatedCells > MAX_CELLS) {
      setErrorMsg(
        `Estimated dataset size (${preview.estimatedCells.toLocaleString()} cells) exceeds the 2,000,000-cell browser guard. Use the CLI for large files or downsample.`
      );
      return;
    }
    setFileName(name);
    setCsvBytes(buffer);
    setCsvPreview(preview);
    setMapping(guessColumnMapping(preview.headers));
  }

  async function handleFileSelect(file: File | undefined) {
    if (!file) return;
    const buf = await file.arrayBuffer();
    handleCsvBuffer(file.name, buf);
  }

  async function handleLoadExample(example: BundledExample) {
    setErrorMsg(null);
    const base = import.meta.env.BASE_URL || "/";
    const resp = await fetch(`${base}${example.csvPath}`);
    if (!resp.ok) {
      setErrorMsg(`Failed to load example '${example.title}'.`);
      return;
    }
    const buf = await resp.arrayBuffer();
    handleCsvBuffer(`${example.id}.csv`, buf);
    setPolicyYaml(example.policyYaml);
    setTab("run");

    if (workerReady) {
      startWorkerRun(buf, example.policyYaml);
    } else {
      pendingRunRef.current = { bytes: buf, yaml: example.policyYaml };
      setRunning(true);
    }
  }

  function applyMapping(next: ColumnGuess) {
    setMapping(next);
    setPolicyYaml((prev) => applyColumnMappingToYaml(prev, next));
  }

  const commitSha = import.meta.env.VITE_GIT_SHA as string | undefined;

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-slate-900 text-white border-b border-slate-800">
        <div className="max-w-6xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <ShieldCheck className="w-6 h-6 text-emerald-400" aria-hidden="true" />
            <div>
              <h1 className="text-lg font-bold tracking-tight">ReleaseGate</h1>
              <p className="text-xs text-slate-300">
                Paired statistical slice regression gate (Pyodide v0.27.5)
              </p>
            </div>
          </div>

          <nav className="flex gap-1" aria-label="Primary navigation">
            {(
              [
                ["run", "Run Check"],
                ["report", "Report"],
                ["examples", "Examples"],
                ["docs", "Docs"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                type="button"
                disabled={id === "report" && !report}
                onClick={() => setTab(id)}
                className={`px-3 py-1.5 text-sm font-medium rounded-md transition ${
                  tab === id
                    ? "bg-white text-slate-900"
                    : "text-slate-200 hover:bg-slate-800 disabled:opacity-40"
                }`}
              >
                {label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <div className="bg-emerald-50 border-b border-emerald-200 text-emerald-900 text-xs">
        <div className="max-w-6xl mx-auto px-4 py-2 flex items-center justify-between gap-2 flex-wrap">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <Lock className="w-3.5 h-3.5" aria-hidden="true" />
            Privacy by design: your CSV runs locally in a browser Web Worker — zero data leaves
            your device.
          </span>
          <span className="text-emerald-800 font-mono">
            {workerReady ? `Python ready (releasegate v${pyVersion})` : "Loading Pyodide..."}
          </span>
        </div>
      </div>

      <main className="flex-1 max-w-6xl w-full mx-auto px-4 py-6 space-y-6">
        {progress && (
          <div
            className="bg-white border border-slate-200 rounded-lg p-3"
            role="progressbar"
            aria-valuenow={progress.pct}
            aria-valuemin={0}
            aria-valuemax={100}
          >
            <div className="flex justify-between text-xs font-medium text-slate-700 mb-1.5">
              <span className="capitalize">{progress.stage}...</span>
              <span>{progress.pct}%</span>
            </div>
            <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
              <div
                className="bg-slate-900 h-full transition-all duration-200"
                style={{ width: `${progress.pct}%` }}
              />
            </div>
          </div>
        )}

        {errorMsg && (
          <div
            role="alert"
            className="bg-red-50 border border-red-300 text-red-900 rounded-lg p-4 text-sm"
          >
            <strong>Error:</strong> {errorMsg}
          </div>
        )}

        {tab === "run" && (
          <div className="space-y-6">
            <div className="flex flex-wrap items-center justify-between gap-3 bg-white border border-slate-200 rounded-lg p-4">
              <div>
                <p className="text-sm font-semibold text-slate-900">
                  Quick start: try a bundled synthetic scenario
                </p>
                <p className="text-xs text-slate-500">
                  Runs the exact Python wheel locally in your browser.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  data-testid="quick-fraud-fail"
                  onClick={() => handleLoadExample(BUNDLED_EXAMPLES[0])}
                  className="px-3 py-1.5 text-xs font-semibold rounded-md bg-red-600 text-white hover:bg-red-700"
                >
                  Run Fraud FAIL Demo
                </button>
                <button
                  type="button"
                  onClick={() => handleLoadExample(BUNDLED_EXAMPLES[1])}
                  className="px-3 py-1.5 text-xs font-semibold rounded-md bg-emerald-600 text-white hover:bg-emerald-700"
                >
                  Run Clean PASS Demo
                </button>
              </div>
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <FileSpreadsheet className="w-4 h-4" aria-hidden="true" />
                  1. Prediction Log CSV (max 100 MB / 2M cells)
                </h2>

                <label
                  onDragOver={(e) => e.preventDefault()}
                  onDrop={(e) => {
                    e.preventDefault();
                    void handleFileSelect(e.dataTransfer.files[0]);
                  }}
                  className="block border-2 border-dashed border-slate-300 rounded-lg p-6 text-center cursor-pointer hover:border-slate-500 transition"
                >
                  <Upload className="w-6 h-6 mx-auto text-slate-400 mb-2" aria-hidden="true" />
                  <span className="text-sm font-medium text-slate-700 block">
                    {fileName
                      ? `Loaded: ${fileName} (~${csvPreview?.estimatedRows.toLocaleString()} rows)`
                      : "Drag & drop a CSV file here, or click to browse"}
                  </span>
                  <input
                    type="file"
                    accept=".csv,text/csv"
                    className="sr-only"
                    onChange={(e) => void handleFileSelect(e.target.files?.[0])}
                  />
                </label>

                {mapping && csvPreview && (
                  <div className="space-y-2">
                    <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                      Column Mapping Wizard
                    </h3>
                    <div className="grid grid-cols-2 gap-2 text-xs">
                      {(
                        [
                          ["baseline_pred", "Baseline pred *"],
                          ["candidate_pred", "Candidate pred *"],
                          ["label", "Ground-truth label"],
                          ["id", "Row ID"],
                        ] as const
                      ).map(([field, label]) => (
                        <label key={field} className="space-y-1">
                          <span className="text-slate-600 block">{label}</span>
                          <select
                            value={mapping[field]}
                            onChange={(e) => applyMapping({ ...mapping, [field]: e.target.value })}
                            className="w-full border border-slate-300 rounded px-2 py-1 bg-white"
                          >
                            <option value="">(none)</option>
                            {csvPreview.headers.map((h) => (
                              <option key={h} value={h}>
                                {h}
                              </option>
                            ))}
                          </select>
                        </label>
                      ))}
                    </div>
                  </div>
                )}

                {csvPreview && csvPreview.rows.length > 0 && (
                  <div className="space-y-1.5">
                    <p className="text-xs text-slate-500">
                      Preview (first {Math.min(50, csvPreview.rows.length)} rows)
                    </p>
                    <div className="max-h-48 overflow-auto border border-slate-200 rounded text-xs">
                      <table className="w-full text-left border-collapse">
                        <thead className="bg-slate-50 sticky top-0">
                          <tr>
                            {csvPreview.headers.map((h) => (
                              <th key={h} className="py-1 px-2 border-b font-mono">
                                {h}
                              </th>
                            ))}
                          </tr>
                        </thead>
                        <tbody>
                          {csvPreview.rows.slice(0, 50).map((row, ri) => (
                            <tr key={ri} className="border-b border-slate-100">
                              {row.map((cell, ci) => (
                                <td key={ci} className="py-1 px-2 font-mono whitespace-nowrap">
                                  {cell}
                                </td>
                              ))}
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </section>

              <section className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-bold text-slate-900">2. Policy YAML</h2>
                  <div className="flex gap-1.5 text-xs">
                    <button
                      type="button"
                      onClick={() => setPolicyYaml(STRICT_POLICY_TEMPLATE)}
                      className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                    >
                      Strict
                    </button>
                    <button
                      type="button"
                      onClick={() => setPolicyYaml(LENIENT_POLICY_TEMPLATE)}
                      className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                    >
                      Lenient
                    </button>
                    <button
                      type="button"
                      onClick={() => setPolicyYaml(NO_LABEL_POLICY_TEMPLATE)}
                      className="px-2 py-1 rounded border border-slate-300 hover:bg-slate-50"
                    >
                      No-Label
                    </button>
                  </div>
                </div>

                <textarea
                  value={policyYaml}
                  onChange={(e) => setPolicyYaml(e.target.value)}
                  rows={14}
                  aria-label="Policy YAML editor"
                  className="w-full font-mono text-xs border border-slate-300 rounded-md p-3 bg-slate-50 focus:outline-none focus:ring-2 focus:ring-slate-900"
                />

                <div className="text-xs">
                  {policyValid.valid ? (
                    <span className="text-emerald-700 font-medium">
                      Policy schema valid (strict Pydantic check)
                    </span>
                  ) : (
                    <span className="text-red-700 font-medium">
                      Invalid policy: {policyValid.error}
                    </span>
                  )}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                  <label className="text-xs text-slate-700 flex items-center gap-2">
                    Bootstrap resamples:
                    <input
                      type="number"
                      min={100}
                      max={5000}
                      step={100}
                      value={bootstrapResamples}
                      onChange={(e) => setBootstrapResamples(Number(e.target.value) || 1000)}
                      className="w-24 border border-slate-300 rounded px-2 py-1 text-xs"
                    />
                  </label>

                  <div className="flex gap-2">
                    {running && (
                      <button
                        type="button"
                        onClick={() => sendToWorker({ type: "CANCEL" })}
                        className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-semibold rounded-md border border-slate-300 text-slate-700 hover:bg-slate-50"
                      >
                        <Square className="w-3.5 h-3.5" aria-hidden="true" />
                        Cancel
                      </button>
                    )}
                    <button
                      type="button"
                      data-testid="run-check-btn"
                      disabled={!workerReady || !csvBytes || !policyValid.valid || running}
                      onClick={() => {
                        if (csvBytes) startWorkerRun(csvBytes, policyYaml);
                      }}
                      className="inline-flex items-center gap-2 px-4 py-2 text-sm font-semibold rounded-md bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-40"
                    >
                      <Play className="w-4 h-4" aria-hidden="true" />
                      {running ? "Running..." : "Run Check"}
                    </button>
                  </div>
                </div>
              </section>
            </div>
          </div>
        )}

        {tab === "report" && report && (
          <ReportView
            report={report}
            exportsData={exportsData}
            onRequestExports={() => sendToWorker({ type: "EXPORT" })}
          />
        )}

        {tab === "examples" && (
          <ExamplesView onLoadExample={(ex) => void handleLoadExample(ex)} disabled={running} />
        )}

        {tab === "docs" && <DocsView />}
      </main>

      <footer className="border-t border-slate-200 bg-white text-xs text-slate-500">
        <div className="max-w-6xl mx-auto px-4 py-3 flex flex-wrap justify-between gap-2">
          <span>ReleaseGate v0.1.0 · Apache-2.0 · Zero telemetry</span>
          <span>
            {commitSha ? (
              <a
                href={`https://github.com/sahilll05/ReleaseGate/commit/${commitSha}`}
                className="underline hover:text-slate-800"
              >
                commit {commitSha.slice(0, 7)}
              </a>
            ) : (
              "local build"
            )}
          </span>
        </div>
      </footer>
    </div>
  );
}
export default App;
