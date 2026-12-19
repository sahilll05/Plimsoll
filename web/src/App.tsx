import { useEffect, useRef, useState } from "react";
import { AnimatePresence, MotionConfig, motion } from "framer-motion";
import {
  ArrowDownRight,
  ChevronRight,
  FileSpreadsheet,
  Lock,
  Play,
  Square,
  Upload,
} from "lucide-react";
import { DocsView } from "./components/DocsView";
import { BUNDLED_EXAMPLES, type BundledExample, ExamplesView } from "./components/ExamplesView";
import { PlimsollMark } from "./components/PlimsollMark";
import { ProjectFlow } from "./components/ProjectFlow";
import { ReportView } from "./components/ReportView";
import { WaterlineHeroVisual } from "./components/WaterlineHeroVisual";
import type {
  ReportData,
  WorkerInMessage,
  WorkerOutMessage,
} from "./types/plimsoll";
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

const EASE = [0.22, 1, 0.36, 1] as const;

const POLICY_PRESETS = [
  { id: "strict", label: "Strict", template: STRICT_POLICY_TEMPLATE },
  { id: "lenient", label: "Lenient", template: LENIENT_POLICY_TEMPLATE },
  { id: "nolabel", label: "No-Label", template: NO_LABEL_POLICY_TEMPLATE },
] as const;

export function App() {
  const [tab, setTab] = useState<ActiveTab>("run");
  const [scrolled, setScrolled] = useState(false);
  const [dragActive, setDragActive] = useState(false);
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
  const [activePreset, setActivePreset] = useState<string>("strict");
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

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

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
      `${base}wheels/plimsoll-0.1.0-py3-none-any.whl`,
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
        window.scrollTo({ top: 0, behavior: "smooth" });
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
        `File '${name}' (${(buffer.byteLength / (1024 * 1024)).toFixed(1)} MB) exceeds the 100 MB browser limit. Use the CLI: pip install plimsoll[cli] && plimsoll check --data "${name}" --policy policy.yaml`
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
    setActivePreset(
      example.id === "fraud-fail" ? "strict" : example.id === "clean-pass" ? "lenient" : "nolabel"
    );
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
    <MotionConfig reducedMotion="user">
      <div className="relative min-h-screen flex flex-col bg-[#09090B] text-[#FAFAFA]">
        {/* Crisp faint hairline grid & film grain — zero glowing AI blobs */}
        <div className="pointer-events-none fixed inset-0 z-0 overflow-hidden" aria-hidden="true">
          <div className="absolute inset-0 plimsoll-grid" />
          <div className="absolute inset-0 plimsoll-grain" />
        </div>

        {/* Solid matte sticky header */}
        <header
          className={`sticky top-0 z-40 transition-colors duration-150 ${
            scrolled
              ? "bg-[#09090B]/95 backdrop-blur-sm border-b border-[#27272A]"
              : "bg-[#09090B]/90 border-b border-[#1E1E22]"
          }`}
        >
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2.5 sm:py-0 sm:h-16 flex flex-wrap sm:flex-nowrap items-center justify-between gap-2.5 sm:gap-4">
            <button
              type="button"
              onClick={() => setTab("run")}
              className="flex items-center gap-3 text-left cursor-pointer group shrink-0"
            >
              <PlimsollMark className="w-8 h-8 sm:w-9 sm:h-9 transition-transform duration-150 group-hover:scale-105" />
              <div>
                <span className="font-display text-base font-bold tracking-tight text-[#FAFAFA] block leading-tight">
                  Plimsoll
                </span>
                <span className="font-mono-tabular text-[10px] tracking-[0.08em] uppercase text-[#71717A] hidden sm:block">
                  ML Release Gate · 1876
                </span>
              </div>
            </button>

            <nav
              className="w-full sm:w-auto flex items-center justify-between sm:justify-start gap-0.5 sm:gap-1 p-1 rounded-lg bg-[#111114] border border-[#27272A]"
              aria-label="Primary navigation"
            >
              {(
                [
                  ["run", "Run Check"],
                  ["report", "Report"],
                  ["examples", "Examples"],
                  ["docs", "Docs"],
                ] as const
              ).map(([id, label]) => {
                const isActive = tab === id;
                const isDisabled = id === "report" && !report;
                return (
                  <button
                    key={id}
                    type="button"
                    disabled={isDisabled}
                    onClick={() => {
                      setTab(id);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    className={`relative px-2.5 sm:px-3.5 py-1.5 text-xs sm:text-sm font-medium rounded-md transition-colors whitespace-nowrap cursor-pointer disabled:cursor-not-allowed ${
                      isActive
                        ? "text-[#FAFAFA]"
                        : "text-[#A1A1AA] hover:text-[#FAFAFA] disabled:opacity-35"
                    }`}
                  >
                    {isActive && (
                      <motion.span
                        layoutId="nav-active-pill"
                        transition={{ duration: 0.2, ease: EASE }}
                        className="absolute inset-0 rounded-md bg-[#18181B] border border-[#3F3F46]"
                      />
                    )}
                    <span className="relative z-10 inline-flex items-center gap-1.5">
                      {label}
                      {id === "report" && report && (
                        <span
                          className={`w-1.5 h-1.5 rounded-full ${
                            report.verdict === "PASS"
                              ? "bg-[#22C55E]"
                              : report.verdict === "WARN"
                                ? "bg-[#F59E0B]"
                                : "bg-[#EF4444]"
                          }`}
                          aria-hidden="true"
                        />
                      )}
                    </span>
                  </button>
                );
              })}
            </nav>
          </div>
        </header>

        {/* Privacy + Pyodide status bar */}
        <div className="relative z-10 border-b border-[#27272A] bg-[#0D0D10]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-2 flex items-center justify-between gap-3 flex-wrap text-xs">
            <span className="inline-flex items-center gap-2 text-[#A1A1AA]">
              <Lock className="w-3.5 h-3.5 text-[#22C55E] shrink-0" aria-hidden="true" />
              <span>
                <strong className="text-[#FAFAFA] font-medium">Privacy by design:</strong> your CSV
                runs locally in a browser Web Worker — zero data leaves your device.
              </span>
            </span>
            <span className="inline-flex items-center gap-2 font-mono-tabular text-[11px] shrink-0">
              <span
                className={`relative inline-flex w-2 h-2 rounded-full ${
                  workerReady ? "text-[#22C55E]" : "text-[#F59E0B]"
                }`}
              >
                <span
                  className={`w-2 h-2 rounded-full live-dot ${
                    workerReady ? "bg-[#22C55E]" : "bg-[#F59E0B]"
                  }`}
                />
              </span>
              <span className={workerReady ? "text-[#4ADE80]" : "text-[#FCD34D]"}>
                {workerReady ? `Python ready (plimsoll v${pyVersion})` : "Loading Pyodide..."}
              </span>
            </span>
          </div>
        </div>

        <main className="relative z-10 flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-12 space-y-12">
          <AnimatePresence>
            {progress && (
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
                transition={{ duration: 0.18 }}
                className="hull-panel p-4"
                role="progressbar"
                aria-valuenow={progress.pct}
                aria-valuemin={0}
                aria-valuemax={100}
              >
                <div className="flex items-center justify-between font-mono-tabular text-xs mb-2">
                  <span className="text-[#FAFAFA] capitalize">{progress.stage}…</span>
                  <span className="text-[#F97316]">{progress.pct}%</span>
                </div>
                <div className="relative w-full h-1.5 bg-[#09090B] rounded-full overflow-hidden border border-[#27272A]">
                  <motion.div
                    className="h-full bg-[#F97316]"
                    initial={{ width: 0 }}
                    animate={{ width: `${Math.max(progress.pct, 4)}%` }}
                    transition={{ duration: 0.22, ease: EASE }}
                  />
                </div>
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence>
            {errorMsg && (
              <motion.div
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                role="alert"
                className="rounded-lg border border-[#7F1D1D] bg-[#170B0D] text-[#FECACA] p-4 text-sm leading-relaxed"
              >
                <strong className="text-[#FCA5A5]">Error:</strong> {errorMsg}
              </motion.div>
            )}
          </AnimatePresence>

          <AnimatePresence mode="wait">
            {tab === "run" && (
              <motion.div
                key="view-run"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.22, ease: EASE }}
                className="space-y-16"
              >
                {/* Asymmetric Hero */}
                <section className="grid lg:grid-cols-12 gap-8 lg:gap-10 items-center pt-2">
                  <div className="lg:col-span-6 space-y-6">
                    <motion.div
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.3, ease: EASE }}
                      className="inline-flex items-center gap-2 px-3 py-1 rounded bg-[#111114] border border-[#27272A] font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-[#A1A1AA]"
                    >
                      <span className="w-1.5 h-1.5 rounded-full bg-[#F97316]" aria-hidden="true" />
                      Slice-Level ML Release Gating
                    </motion.div>

                    <motion.h1
                      initial={{ opacity: 0, y: 12 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.35, delay: 0.05, ease: EASE }}
                      className="font-display text-4xl sm:text-5xl font-bold tracking-[-0.03em] leading-[1.06] text-[#FAFAFA]"
                    >
                      Draw the load line{" "}
                      <span className="text-[#F97316]">your model cannot cross.</span>
                    </motion.h1>

                    <motion.p
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.35, delay: 0.1, ease: EASE }}
                      className="text-base text-[#A1A1AA] leading-relaxed max-w-xl"
                    >
                      Overall accuracy can climb while a region, cohort, or price band silently
                      breaks. Plimsoll tests every discovered slice with paired statistics and
                      BH-FDR control — right in your browser, with zero uploads.
                    </motion.p>

                    <motion.div
                      initial={{ opacity: 0, y: 10 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ duration: 0.35, delay: 0.15, ease: EASE }}
                      className="flex flex-wrap items-center gap-3"
                    >
                      <button
                        type="button"
                        data-testid="quick-fraud-fail"
                        onClick={() => void handleLoadExample(BUNDLED_EXAMPLES[0])}
                        className="btn-primary min-h-[44px] inline-flex items-center gap-2 px-5 py-2.5 text-sm rounded-md cursor-pointer"
                      >
                        <Play className="w-4 h-4" aria-hidden="true" />
                        Run Fraud FAIL Demo
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleLoadExample(BUNDLED_EXAMPLES[1])}
                        className="min-h-[44px] inline-flex items-center gap-2 px-4 py-2.5 text-sm font-medium rounded-md border border-[#27272A] bg-[#111114] text-[#FAFAFA] hover:border-[#3F3F46] hover:bg-[#18181B] transition cursor-pointer"
                      >
                        Run Clean PASS Demo
                      </button>
                      <a
                        href="#workspace"
                        className="inline-flex items-center gap-1 px-2 py-2 text-sm text-[#A1A1AA] hover:text-[#FAFAFA] transition"
                      >
                        Upload CSV <ArrowDownRight className="w-4 h-4" aria-hidden="true" />
                      </a>
                    </motion.div>

                    <motion.div
                      initial={{ opacity: 0 }}
                      animate={{ opacity: 1 }}
                      transition={{ duration: 0.4, delay: 0.2 }}
                      className="grid grid-cols-3 gap-4 pt-5 border-t border-[#27272A]"
                    >
                      <div>
                        <p className="font-mono-tabular text-xl sm:text-2xl font-semibold text-[#FAFAFA]">
                          9 / 10
                        </p>
                        <p className="text-[11px] sm:text-xs text-[#71717A] mt-0.5">
                          Hidden regressions caught{" "}
                          <span className="text-[#A1A1AA]">(vs 0/10 naive)</span>
                        </p>
                      </div>
                      <div>
                        <p className="font-mono-tabular text-xl sm:text-2xl font-semibold text-[#4ADE80]">
                          0.002
                        </p>
                        <p className="text-[11px] sm:text-xs text-[#71717A] mt-0.5">
                          Null false-fail rate{" "}
                          <span className="text-[#A1A1AA]">(BH-FDR)</span>
                        </p>
                      </div>
                      <div>
                        <p className="font-mono-tabular text-xl sm:text-2xl font-semibold text-[#F97316]">
                          0 B
                        </p>
                        <p className="text-[11px] sm:text-xs text-[#71717A] mt-0.5">
                          Data uploaded{" "}
                          <span className="text-[#A1A1AA]">(local WASM)</span>
                        </p>
                      </div>
                    </motion.div>
                  </div>

                  <motion.div
                    initial={{ opacity: 0, y: 12 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.42, delay: 0.08, ease: EASE }}
                    className="lg:col-span-6"
                  >
                    <WaterlineHeroVisual />
                  </motion.div>
                </section>

                {/* Interactive Project Flow */}
                <ProjectFlow />

                {/* Interactive Evaluation Workspace */}
                <section id="workspace" className="space-y-5" aria-labelledby="workspace-heading">
                  <div className="flex flex-wrap items-end justify-between gap-4">
                    <div>
                      <p className="font-mono-tabular text-[11px] uppercase tracking-[0.18em] text-[#F97316]">
                        [ 02 // Evaluation Workspace ]
                      </p>
                      <h2
                        id="workspace-heading"
                        className="font-display text-2xl sm:text-3xl font-semibold tracking-tight text-[#FAFAFA] mt-1.5"
                      >
                        Run your own prediction log
                      </h2>
                    </div>
                    <p className="font-mono-tabular text-[11px] text-[#71717A]">
                      LIMIT: 100 MB · 2,000,000 CELLS · PYODIDE v0.27.5
                    </p>
                  </div>

                  <div className="grid lg:grid-cols-2 gap-6 items-start">
                    <div className="hull-panel crop-marks p-5 sm:p-6 space-y-5">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="font-display text-base font-semibold text-[#FAFAFA] flex items-center gap-2.5">
                          <span className="inline-flex items-center justify-center w-7 h-7 rounded-md bg-[#18181B] border border-[#27272A] text-[#F97316]">
                            <FileSpreadsheet className="w-4 h-4" aria-hidden="true" />
                          </span>
                          01. Prediction Log CSV
                        </h3>
                        {csvPreview && (
                          <span className="font-mono-tabular text-[11px] px-2 py-0.5 rounded bg-[#0D1912] border border-[#14532D] text-[#4ADE80]">
                            ~{csvPreview.estimatedRows.toLocaleString()} rows
                          </span>
                        )}
                      </div>

                      <label
                        onDragOver={(e) => {
                          e.preventDefault();
                          setDragActive(true);
                        }}
                        onDragLeave={() => setDragActive(false)}
                        onDrop={(e) => {
                          e.preventDefault();
                          setDragActive(false);
                          void handleFileSelect(e.dataTransfer.files[0]);
                        }}
                        className={`block border border-dashed rounded-lg p-7 text-center cursor-pointer transition-colors ${
                          dragActive
                            ? "border-[#F97316] bg-[#18120D]"
                            : fileName
                              ? "border-[#166534] bg-[#0B140E] hover:border-[#22C55E]"
                              : "border-[#3F3F46] bg-[#09090B] hover:border-[#71717A] hover:bg-[#141418]"
                        }`}
                      >
                        <Upload
                          className={`w-6 h-6 mx-auto mb-2.5 ${
                            dragActive ? "text-[#F97316]" : fileName ? "text-[#22C55E]" : "text-[#71717A]"
                          }`}
                          aria-hidden="true"
                        />
                        <span className="text-sm font-medium text-[#FAFAFA] block">
                          {fileName
                            ? `Loaded: ${fileName} (~${csvPreview?.estimatedRows.toLocaleString()} rows)`
                            : "Drop a paired prediction CSV here, or click to browse"}
                        </span>
                        <span className="font-mono-tabular text-[11px] text-[#71717A] block mt-1">
                          {fileName
                            ? "Click or drop another file to replace"
                            : "Processed entirely inside your local Web Worker"}
                        </span>
                        <input
                          type="file"
                          accept=".csv,text/csv"
                          className="sr-only"
                          onChange={(e) => void handleFileSelect(e.target.files?.[0])}
                        />
                      </label>

                      {mapping && csvPreview && (
                        <div className="space-y-2.5">
                          <h4 className="font-mono-tabular text-[11px] uppercase tracking-[0.14em] text-[#A1A1AA]">
                            Column Mapping Wizard
                          </h4>
                          <div className="grid grid-cols-2 gap-3 text-xs">
                            {(
                              [
                                ["baseline_pred", "Baseline pred *"],
                                ["candidate_pred", "Candidate pred *"],
                                ["label", "Ground-truth label"],
                                ["id", "Row ID"],
                              ] as const
                            ).map(([field, label]) => (
                              <label key={field} className="space-y-1.5">
                                <span className="text-[#A1A1AA] block">{label}</span>
                                <select
                                  value={mapping[field]}
                                  onChange={(e) =>
                                    applyMapping({ ...mapping, [field]: e.target.value })
                                  }
                                  className="w-full font-mono-tabular text-xs border border-[#27272A] rounded-md px-2.5 py-2 bg-[#09090B] text-[#FAFAFA] focus:outline-none focus:border-[#52525B]"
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
                        <div className="space-y-2">
                          <div className="flex items-center justify-between text-[11px] font-mono-tabular text-[#71717A]">
                            <span>PREVIEW (FIRST {Math.min(50, csvPreview.rows.length)} ROWS)</span>
                            <span>{csvPreview.headers.length} COLUMNS</span>
                          </div>
                          <div className="max-h-52 overflow-auto border border-[#27272A] rounded-md bg-[#09090B] text-xs">
                            <table className="w-full text-left border-collapse">
                              <thead className="bg-[#141418] sticky top-0 border-b border-[#27272A]">
                                <tr>
                                  {csvPreview.headers.map((h) => (
                                    <th
                                      key={h}
                                      className="py-2 px-2.5 font-mono-tabular text-[11px] font-medium text-[#FAFAFA] whitespace-nowrap"
                                    >
                                      {h}
                                    </th>
                                  ))}
                                </tr>
                              </thead>
                              <tbody className="divide-y divide-[#1E1E22]">
                                {csvPreview.rows.slice(0, 50).map((row, ri) => (
                                  <tr key={ri} className="hover:bg-[#141418] transition-colors">
                                    {row.map((cell, ci) => (
                                      <td
                                        key={ci}
                                        className="py-1.5 px-2.5 font-mono-tabular text-[11px] text-[#D4D4D8] whitespace-nowrap"
                                      >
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
                    </div>

                    <div className="hull-panel crop-marks p-5 sm:p-6 space-y-5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h3 className="font-display text-base font-semibold text-[#FAFAFA]">
                          02. Policy YAML
                        </h3>
                        <div className="flex gap-1 p-0.5 rounded-md bg-[#09090B] border border-[#27272A]">
                          {POLICY_PRESETS.map((preset) => (
                            <button
                              key={preset.id}
                              type="button"
                              onClick={() => {
                                setPolicyYaml(preset.template);
                                setActivePreset(preset.id);
                              }}
                              className={`px-2.5 py-1 rounded font-mono-tabular text-[11px] transition cursor-pointer ${
                                activePreset === preset.id
                                  ? "bg-[#18181B] text-[#FAFAFA] border border-[#3F3F46]"
                                  : "text-[#A1A1AA] hover:text-[#FAFAFA] border border-transparent"
                              }`}
                            >
                              {preset.label}
                            </button>
                          ))}
                        </div>
                      </div>

                      <textarea
                        value={policyYaml}
                        onChange={(e) => {
                          setPolicyYaml(e.target.value);
                          setActivePreset("custom");
                        }}
                        rows={15}
                        spellCheck={false}
                        aria-label="Policy YAML editor"
                        className="w-full font-mono-tabular text-xs leading-relaxed border border-[#27272A] rounded-md p-3.5 bg-[#09090B] text-[#E4E4E7] focus:outline-none focus:border-[#52525B]"
                      />

                      <div className="flex items-center gap-2 text-xs">
                        <span
                          className={`w-2 h-2 rounded-full shrink-0 ${
                            policyValid.valid ? "bg-[#22C55E]" : "bg-[#EF4444]"
                          }`}
                          aria-hidden="true"
                        />
                        {policyValid.valid ? (
                          <span className="text-[#4ADE80] font-medium">
                            Policy schema valid (strict Pydantic check)
                          </span>
                        ) : (
                          <span className="text-[#FCA5A5] font-medium">
                            Invalid policy: {policyValid.error}
                          </span>
                        )}
                      </div>

                      <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-[#27272A]">
                        <label className="text-xs text-[#A1A1AA] flex items-center gap-2.5">
                          <span className="font-mono-tabular uppercase tracking-[0.06em] text-[11px]">
                            Bootstrap resamples
                          </span>
                          <input
                            type="number"
                            min={100}
                            max={5000}
                            step={100}
                            value={bootstrapResamples}
                            onChange={(e) => setBootstrapResamples(Number(e.target.value) || 1000)}
                            className="w-24 font-mono-tabular border border-[#27272A] rounded-md px-2.5 py-1.5 text-xs bg-[#09090B] text-[#FAFAFA] focus:outline-none focus:border-[#52525B]"
                          />
                        </label>

                        <div className="flex gap-2">
                          {running && (
                            <button
                              type="button"
                              onClick={() => sendToWorker({ type: "CANCEL" })}
                              className="inline-flex items-center gap-1.5 px-3.5 py-2 text-sm font-medium rounded-md border border-[#27272A] bg-[#18181B] text-[#FAFAFA] hover:border-[#3F3F46] transition cursor-pointer"
                            >
                              <Square className="w-3.5 h-3.5 text-[#EF4444]" aria-hidden="true" />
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
                            className="btn-primary min-h-[42px] inline-flex items-center gap-2 px-5 py-2 text-sm rounded-md disabled:opacity-35 disabled:cursor-not-allowed cursor-pointer"
                          >
                            <Play className="w-4 h-4" aria-hidden="true" />
                            {running ? "Running…" : "Run Check"}
                          </button>
                        </div>
                      </div>
                    </div>
                  </div>
                </section>
              </motion.div>
            )}

            {tab === "report" && report && (
              <motion.div
                key="view-report"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2, ease: EASE }}
              >
                <ReportView
                  report={report}
                  exportsData={exportsData}
                  onRequestExports={() => sendToWorker({ type: "EXPORT" })}
                />
              </motion.div>
            )}

            {tab === "examples" && (
              <motion.div
                key="view-examples"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2, ease: EASE }}
              >
                <ExamplesView onLoadExample={(ex) => void handleLoadExample(ex)} disabled={running} />
              </motion.div>
            )}

            {tab === "docs" && (
              <motion.div
                key="view-docs"
                initial={{ opacity: 0, y: 8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.2, ease: EASE }}
              >
                <DocsView />
              </motion.div>
            )}
          </AnimatePresence>
        </main>

        <footer className="relative z-10 mt-16 border-t border-[#27272A] bg-[#09090B]">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-10 grid sm:grid-cols-2 lg:grid-cols-4 gap-8 text-xs">
            <div className="lg:col-span-2 space-y-3">
              <div className="flex items-center gap-2.5">
                <PlimsollMark className="w-7 h-7" />
                <span className="font-display text-base font-bold text-[#FAFAFA]">Plimsoll</span>
              </div>
              <p className="text-[#71717A] leading-relaxed max-w-md">
                Slice-level, statistically verified release gating for tabular ML models. Named
                after the 1876 load line mark that stops overloaded ships from sailing.
              </p>
            </div>

            <div className="space-y-2.5">
              <p className="font-mono-tabular text-[10px] uppercase tracking-[0.14em] text-[#A1A1AA]">
                Interfaces
              </p>
              <ul className="space-y-1.5 text-[#71717A]">
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTab("run");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    className="inline-flex items-center gap-1 hover:text-[#FAFAFA] transition cursor-pointer"
                  >
                    <ChevronRight className="w-3 h-3" aria-hidden="true" /> Browser WASM Gate
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTab("examples");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    className="inline-flex items-center gap-1 hover:text-[#FAFAFA] transition cursor-pointer"
                  >
                    <ChevronRight className="w-3 h-3" aria-hidden="true" /> Synthetic Scenarios
                  </button>
                </li>
                <li>
                  <button
                    type="button"
                    onClick={() => {
                      setTab("docs");
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    className="inline-flex items-center gap-1 hover:text-[#FAFAFA] transition cursor-pointer"
                  >
                    <ChevronRight className="w-3 h-3" aria-hidden="true" /> Statistical Methodology
                  </button>
                </li>
              </ul>
            </div>

            <div className="space-y-2.5">
              <p className="font-mono-tabular text-[10px] uppercase tracking-[0.14em] text-[#A1A1AA]">
                Build &amp; Source
              </p>
              <ul className="space-y-1.5 font-mono-tabular text-[#71717A]">
                <li>Plimsoll v0.1.0 · Apache-2.0</li>
                <li>Zero telemetry · Zero upload</li>
                <li>
                  {commitSha ? (
                    <a
                      href={`https://github.com/sahilll05/Plimsoll/commit/${commitSha}`}
                      className="text-[#F97316] hover:text-[#FB923C] underline underline-offset-4"
                    >
                      commit {commitSha.slice(0, 7)}
                    </a>
                  ) : (
                    <span>local build</span>
                  )}
                </li>
              </ul>
            </div>
          </div>
        </footer>
      </div>
    </MotionConfig>
  );
}
export default App;
