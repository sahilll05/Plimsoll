export type Verdict = "PASS" | "WARN" | "FAIL";
export type RuleStatus = "pass" | "warn" | "fail";
export type SliceClassification = "regression" | "suspected" | "improvement" | "ok";

export interface OverallResult {
  metric: string;
  baseline: number | null;
  candidate: number | null;
  delta: number | null;
  ci95: [number, number] | null;
  n: number;
  confusion_counts?: Record<string, number> | null;
  disagreement_rate?: number | null;
}

export interface RuleResult {
  id: string;
  type: string;
  status: RuleStatus;
  message: string;
  evidence_slices: string[];
  observed: number | null;
  threshold: number | null;
}

export interface SliceResult {
  id: string;
  definition: string;
  predicates: Array<{ feature: string; op: string; value: unknown }>;
  depth: number;
  parents: string[];
  n: number;
  baseline: number | null;
  candidate: number | null;
  delta: number | null;
  ci95: [number, number] | null;
  p_raw: number;
  p_adjusted: number;
  test: string;
  b: number | null;
  c: number | null;
  classification: SliceClassification;
  exploratory: boolean;
  protected: boolean;
}

export interface LatencyResult {
  baseline_p95_ms: number;
  candidate_p95_ms: number;
  ratio: number;
  baseline_ci95?: [number, number] | null;
  candidate_ci95?: [number, number] | null;
  ratio_ci95?: [number, number] | null;
}

export interface ReportData {
  report_version: number;
  verdict: Verdict;
  summary: string;
  overall: OverallResult;
  rules: RuleResult[];
  slices: SliceResult[];
  latency: LatencyResult | null;
  data_quality: {
    rows: number;
    rows_with_label: number;
    excluded_null_labels: number;
    warnings: string[];
  };
  effective_policy: Record<string, unknown>;
  meta: {
    tool_version: string;
    report_version: number;
    data_hash: string;
    policy_hash: string;
    random_seed: number;
    slices_tested: number;
    slices_skipped_low_support: number;
    runtime_seconds: number;
    created_at: string;
  };
}

export interface RunOptions {
  bootstrapResamples?: number;
  maxCells?: number;
  seed?: number;
}

export type WorkerInMessage =
  | { type: "INIT"; wheelUrl: string }
  | { type: "RUN"; csvBytes: ArrayBuffer; policyYaml: string; options: RunOptions }
  | { type: "VALIDATE_POLICY"; policyYaml: string }
  | { type: "EXPORT" }
  | { type: "CANCEL" };

export type WorkerOutMessage =
  | { type: "READY"; version: string }
  | { type: "PROGRESS"; stage: string; pct: number }
  | { type: "POLICY_STATUS"; valid: boolean; error?: string }
  | { type: "RESULT"; reportJson: string }
  | { type: "EXPORTS"; reportMd: string; reportHtml: string }
  | { type: "ERROR"; code: string; message: string };
