import type { WorkerInMessage, WorkerOutMessage } from "../types/releasegate";

const PYODIDE_INDEX_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.5/full/";
const PYODIDE_MJS_URL = `${PYODIDE_INDEX_URL}pyodide.mjs`;
const PYODIDE_MJS_SRI =
  "sha384-J+AHtem0UqcNg3Xb22eVBViLVz8HX/UCQNje892q5Xs3Eb558Nk0uCccEK7bPLu2";

interface PyodideProxy {
  loadPackage(names: string[]): Promise<void>;
  runPythonAsync(code: string): Promise<unknown>;
  globals: {
    set(name: string, value: unknown): void;
    get(name: string): unknown;
  };
}

let pyodide: PyodideProxy | null = null;
let initPromise: Promise<void> | null = null;
let cancelled = false;

function post(msg: WorkerOutMessage): void {
  self.postMessage(msg);
}

async function initRuntime(wheelUrl: string): Promise<void> {
  if (pyodide) return;
  if (initPromise) return initPromise;

  initPromise = (async () => {
    post({ type: "PROGRESS", stage: "loading runtime", pct: 5 });

    // Pre-fetch with Subresource Integrity verification before module import.
    const resp = await fetch(PYODIDE_MJS_URL, { integrity: PYODIDE_MJS_SRI });
    if (!resp.ok) {
      throw new Error(`Failed to fetch Pyodide runtime (${resp.status}).`);
    }

    const mod = (await import(/* @vite-ignore */ PYODIDE_MJS_URL)) as {
      loadPyodide: (opts: { indexURL: string }) => Promise<PyodideProxy>;
    };
    const instance = await mod.loadPyodide({ indexURL: PYODIDE_INDEX_URL });

    post({ type: "PROGRESS", stage: "loading Python packages", pct: 25 });
    await instance.loadPackage([
      "numpy",
      "pandas",
      "scipy",
      "pydantic",
      "pyyaml",
      "jinja2",
    ]);

    post({ type: "PROGRESS", stage: "installing releasegate", pct: 45 });
    const wheelResp = await fetch(wheelUrl);
    if (!wheelResp.ok) {
      throw new Error(`Failed to fetch ReleaseGate wheel (${wheelResp.status}).`);
    }
    const wheelBytes = new Uint8Array(await wheelResp.arrayBuffer());
    instance.globals.set("_rg_wheel_bytes", wheelBytes);
    await instance.runPythonAsync(`
import io, sysconfig, zipfile
purelib = sysconfig.get_paths()["purelib"]
with zipfile.ZipFile(io.BytesIO(bytes(_rg_wheel_bytes.to_py()))) as zf:
    zf.extractall(purelib)
import importlib
importlib.invalidate_caches()
import releasegate
from releasegate import load_policy_from_yaml, run_check

_rg_last_report = None

def _rg_validate_policy(yaml_text: str):
    try:
        load_policy_from_yaml(yaml_text)
        return {"valid": True, "error": ""}
    except Exception as exc:
        return {"valid": False, "error": str(exc)}

def _rg_run(csv_bytes, policy_yaml: str, bootstrap_resamples: int, max_cells: int, seed, progress_cb):
    global _rg_last_report
    policy = load_policy_from_yaml(policy_yaml)
    stats_cfg = policy.statistics.model_copy(
        update={
            "bootstrap_resamples": int(bootstrap_resamples),
            "random_seed": int(seed) if seed is not None else policy.statistics.random_seed,
        }
    )
    policy = policy.model_copy(update={"statistics": stats_cfg})
    raw = bytes(csv_bytes.to_py())
    report = run_check(
        raw,
        policy,
        max_cells=int(max_cells),
        progress_callback=lambda stage, pct: progress_cb(str(stage), int(pct)),
    )
    _rg_last_report = report
    return report.to_json()

def _rg_exports():
    if _rg_last_report is None:
        return ("", "")
    return (_rg_last_report.to_markdown(), _rg_last_report.to_html())
`);

    const ver = (await instance.runPythonAsync("releasegate.__version__")) as string;
    pyodide = instance;
    post({ type: "READY", version: String(ver) });
  })();

  return initPromise;
}

self.onmessage = async (event: MessageEvent<WorkerInMessage>) => {
  const msg = event.data;
  try {
    if (msg.type === "CANCEL") {
      cancelled = true;
      return;
    }

    if (msg.type === "INIT") {
      await initRuntime(msg.wheelUrl);
      return;
    }

    if (!pyodide) {
      post({ type: "ERROR", code: "NOT_READY", message: "Pyodide runtime is still loading." });
      return;
    }

    if (msg.type === "VALIDATE_POLICY") {
      pyodide.globals.set("_rg_tmp_yaml", msg.policyYaml);
      const resJson = (await pyodide.runPythonAsync(
        "import json; json.dumps(_rg_validate_policy(_rg_tmp_yaml))"
      )) as string;
      const parsed = JSON.parse(resJson) as { valid: boolean; error: string };
      post({
        type: "POLICY_STATUS",
        valid: parsed.valid,
        error: parsed.error || undefined,
      });
      return;
    }

    if (msg.type === "EXPORT") {
      const expJson = (await pyodide.runPythonAsync(
        "import json; md, h = _rg_exports(); json.dumps({'md': md, 'html': h})"
      )) as string;
      const parsed = JSON.parse(expJson) as { md: string; html: string };
      post({ type: "EXPORTS", reportMd: parsed.md, reportHtml: parsed.html });
      return;
    }

    if (msg.type === "RUN") {
      cancelled = false;
      const progressCb = (stage: string, pct: number) => {
        if (cancelled) {
          throw new Error("CANCELLED");
        }
        post({ type: "PROGRESS", stage, pct });
      };
      pyodide.globals.set("_rg_csv_bytes", new Uint8Array(msg.csvBytes));
      pyodide.globals.set("_rg_policy_yaml", msg.policyYaml);
      pyodide.globals.set("_rg_boot", msg.options.bootstrapResamples ?? 1000);
      pyodide.globals.set("_rg_max_cells", msg.options.maxCells ?? 2_000_000);
      pyodide.globals.set("_rg_seed", msg.options.seed ?? null);
      pyodide.globals.set("_rg_progress", progressCb);

      const reportJson = (await pyodide.runPythonAsync(
        "_rg_run(_rg_csv_bytes, _rg_policy_yaml, _rg_boot, _rg_max_cells, _rg_seed, _rg_progress)"
      )) as string;

      if (cancelled) {
        post({ type: "ERROR", code: "CANCELLED", message: "Evaluation cancelled by user." });
        return;
      }
      post({ type: "RESULT", reportJson });
    }
  } catch (err) {
    const message = err instanceof Error ? err.message : String(err);
    const code = message.includes("CANCELLED") ? "CANCELLED" : "RUN_FAILED";
    post({ type: "ERROR", code, message });
  }
};
