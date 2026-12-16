import YAML from "yaml";

export const MAX_FILE_BYTES = 100 * 1024 * 1024;
export const MAX_CELLS = 2_000_000;

export interface CsvPreview {
  headers: string[];
  rows: string[][];
  estimatedRows: number;
  estimatedCells: number;
}

export interface ColumnGuess {
  id: string;
  label: string;
  baseline_pred: string;
  candidate_pred: string;
  baseline_score: string;
  candidate_score: string;
  baseline_latency_ms: string;
  candidate_latency_ms: string;
}

function parseCsvLine(line: string): string[] {
  const cells: string[] = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === "," && !inQuotes) {
      cells.push(cur.trim());
      cur = "";
    } else {
      cur += ch;
    }
  }
  cells.push(cur.trim());
  return cells;
}

export function previewCsvBytes(buffer: ArrayBuffer, maxRows = 50): CsvPreview {
  const decoder = new TextDecoder("utf-8", { fatal: false });
  // Decode up to first 2 MB for preview; count newlines across full buffer quickly.
  const sampleBytes = buffer.byteLength > 2_000_000 ? buffer.slice(0, 2_000_000) : buffer;
  const text = decoder.decode(sampleBytes);
  const rawLines = text.split(/\r?\n/).filter((l) => l.length > 0);
  const headers = rawLines.length > 0 ? parseCsvLine(rawLines[0]) : [];
  const rows = rawLines.slice(1, maxRows + 1).map(parseCsvLine);

  const view = new Uint8Array(buffer);
  let newlineCount = 0;
  for (let i = 0; i < view.length; i += 1) {
    if (view[i] === 10) newlineCount += 1;
  }
  const estimatedRows = Math.max(rows.length, newlineCount > 0 ? newlineCount - 1 : rows.length);
  return {
    headers,
    rows,
    estimatedRows,
    estimatedCells: estimatedRows * headers.length,
  };
}

function pickFirst(headers: string[], candidates: string[]): string {
  const lowerMap = new Map(headers.map((h) => [h.toLowerCase(), h]));
  for (const cand of candidates) {
    const found = lowerMap.get(cand);
    if (found) return found;
  }
  return "";
}

export function guessColumnMapping(headers: string[]): ColumnGuess {
  return {
    id: pickFirst(headers, ["txn_id", "id", "row_id", "request_id"]),
    label: pickFirst(headers, ["label", "y_true", "target", "is_fraud", "ground_truth"]),
    baseline_pred: pickFirst(headers, ["baseline_pred", "base_pred", "y_base", "pred_baseline"]),
    candidate_pred: pickFirst(headers, ["candidate_pred", "cand_pred", "y_cand", "pred_candidate"]),
    baseline_score: pickFirst(headers, ["baseline_score", "baseline_proba", "base_score"]),
    candidate_score: pickFirst(headers, ["candidate_score", "candidate_proba", "cand_score"]),
    baseline_latency_ms: pickFirst(headers, ["baseline_latency_ms", "base_lat", "base_latency"]),
    candidate_latency_ms: pickFirst(headers, ["candidate_latency_ms", "cand_lat", "cand_latency"]),
  };
}

export function applyColumnMappingToYaml(policyYaml: string, mapping: ColumnGuess): string {
  const parsed = YAML.parse(policyYaml);
  if (!parsed || typeof parsed !== "object") return policyYaml;
  const doc = parsed as Record<string, unknown>;
  const dataSection = ((doc.data as Record<string, unknown> | undefined) ?? {}) as Record<
    string,
    unknown
  >;
  const cols: Record<string, string | null> = {
    baseline_pred: mapping.baseline_pred || "baseline_pred",
    candidate_pred: mapping.candidate_pred || "candidate_pred",
  };
  cols.id = mapping.id || null;
  cols.label = mapping.label || null;
  if (mapping.baseline_score) cols.baseline_score = mapping.baseline_score;
  if (mapping.candidate_score) cols.candidate_score = mapping.candidate_score;
  if (mapping.baseline_latency_ms) cols.baseline_latency_ms = mapping.baseline_latency_ms;
  if (mapping.candidate_latency_ms) cols.candidate_latency_ms = mapping.candidate_latency_ms;

  dataSection.columns = cols;
  if (mapping.id) {
    dataSection.exclude_features = [mapping.id];
  }
  doc.data = dataSection;
  return YAML.stringify(doc);
}

export const STRICT_POLICY_TEMPLATE = `version: 1

data:
  task: binary_classification
  positive_label: 1
  columns:
    id: txn_id
    label: label
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
    baseline_score: baseline_score
    candidate_score: candidate_score
    baseline_latency_ms: baseline_latency_ms
    candidate_latency_ms: candidate_latency_ms
  slice_features: auto
  exclude_features: [txn_id]

metric: accuracy
average: binary

slicing:
  max_depth: 2
  min_slice_support: 150
  numeric_bins: 4
  max_categories: 20

statistics:
  alpha: 0.05
  bootstrap_resamples: 1000
  random_seed: 1234

rules:
  - id: overall-no-regression
    type: overall_delta
    min_delta: -0.005

  - id: slice-regression
    type: slice_delta
    max_regression: 0.02
    protected_slices:
      - where: "region == 'APAC'"
        max_regression: 0.015

  - id: latency-abs
    type: latency_p95
    max_ms: 95

  - id: latency-ratio
    type: latency_p95_ratio
    max_ratio: 1.25

on_insufficient_data: warn
`;

export const LENIENT_POLICY_TEMPLATE = `version: 1

data:
  task: binary_classification
  positive_label: 1
  columns:
    id: txn_id
    label: label
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
  slice_features: auto
  exclude_features: [txn_id]

metric: accuracy
average: binary

slicing:
  max_depth: 2
  min_slice_support: 200
  numeric_bins: 4

statistics:
  alpha: 0.05
  bootstrap_resamples: 1000
  random_seed: 1234

rules:
  - id: overall-no-regression
    type: overall_delta
    min_delta: -0.02

  - id: slice-regression
    type: slice_delta
    max_regression: 0.05

on_insufficient_data: warn
`;

export const NO_LABEL_POLICY_TEMPLATE = `version: 1

data:
  task: binary_classification
  positive_label: 1
  columns:
    id: txn_id
    label: null
    baseline_pred: baseline_pred
    candidate_pred: candidate_pred
  slice_features: auto
  exclude_features: [txn_id]

metric: accuracy

slicing:
  max_depth: 2
  min_slice_support: 200
  numeric_bins: 4

statistics:
  alpha: 0.05
  bootstrap_resamples: 1000
  random_seed: 1234

rules:
  - id: max-disagreement
    type: disagreement_rate
    max_rate: 0.01

on_insufficient_data: warn
`;
