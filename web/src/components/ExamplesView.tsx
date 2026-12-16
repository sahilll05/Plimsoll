import { AlertTriangle, CheckCircle2, Play, XCircle } from "lucide-react";
import {
  LENIENT_POLICY_TEMPLATE,
  NO_LABEL_POLICY_TEMPLATE,
  STRICT_POLICY_TEMPLATE,
} from "../utils/csvPreview";

export interface BundledExample {
  id: string;
  title: string;
  description: string;
  expectedVerdict: "PASS" | "WARN" | "FAIL";
  csvPath: string;
  policyYaml: string;
}

export const BUNDLED_EXAMPLES: BundledExample[] = [
  {
    id: "fraud-fail",
    title: "Fraud Model — Hidden APAC Regression",
    description:
      "8,000 rows where overall accuracy improves (+1.0 pp), but APAC high-amount predictions regress significantly.",
    expectedVerdict: "FAIL",
    csvPath: "examples/fraud_fail.csv",
    policyYaml: STRICT_POLICY_TEMPLATE,
  },
  {
    id: "clean-pass",
    title: "Clean Candidate — Safe Promotion",
    description:
      "1,500 rows with overall improvement and zero statistically significant slice regressions.",
    expectedVerdict: "PASS",
    csvPath: "examples/clean_pass.csv",
    policyYaml: LENIENT_POLICY_TEMPLATE,
  },
  {
    id: "nolabel-warn",
    title: "No-Label Disagreement Mode",
    description:
      "1,500 rows without ground-truth labels; evaluates prediction disagreement rate with Wilson CIs (verdict capped at WARN).",
    expectedVerdict: "WARN",
    csvPath: "examples/nolabel_warn.csv",
    policyYaml: NO_LABEL_POLICY_TEMPLATE,
  },
];

interface ExamplesViewProps {
  onLoadExample: (example: BundledExample) => void;
  disabled?: boolean;
}

export function ExamplesView({ onLoadExample, disabled }: ExamplesViewProps) {
  return (
    <div className="grid md:grid-cols-3 gap-4">
      {BUNDLED_EXAMPLES.map((ex) => {
        const Icon =
          ex.expectedVerdict === "PASS"
            ? CheckCircle2
            : ex.expectedVerdict === "WARN"
              ? AlertTriangle
              : XCircle;
        const badgeColor =
          ex.expectedVerdict === "PASS"
            ? "text-emerald-700 bg-emerald-50 border-emerald-200"
            : ex.expectedVerdict === "WARN"
              ? "text-amber-700 bg-amber-50 border-amber-200"
              : "text-red-700 bg-red-50 border-red-200";

        return (
          <div
            key={ex.id}
            className="bg-white border border-slate-200 rounded-lg p-5 flex flex-col justify-between gap-4"
          >
            <div className="space-y-2">
              <span
                className={`inline-flex items-center gap-1 text-xs font-semibold px-2 py-0.5 rounded border ${badgeColor}`}
              >
                <Icon className="w-3.5 h-3.5" aria-hidden="true" />
                Expected: {ex.expectedVerdict}
              </span>
              <h3 className="text-base font-bold text-slate-900">{ex.title}</h3>
              <p className="text-sm text-slate-600">{ex.description}</p>
            </div>
            <button
              type="button"
              disabled={disabled}
              onClick={() => onLoadExample(ex)}
              data-testid={`load-example-${ex.id}`}
              className="inline-flex items-center justify-center gap-2 px-4 py-2 text-sm font-semibold rounded-md bg-slate-900 text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Play className="w-4 h-4" aria-hidden="true" />
              Load & Run Example
            </button>
          </div>
        );
      })}
    </div>
  );
}
