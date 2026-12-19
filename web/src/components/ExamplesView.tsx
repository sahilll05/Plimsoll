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
      "8,000 rows where overall accuracy improves (+0.97 pp), but APAC high-amount predictions regress significantly past the −2.0 pp load line.",
    expectedVerdict: "FAIL",
    csvPath: "examples/fraud_fail.csv",
    policyYaml: STRICT_POLICY_TEMPLATE,
  },
  {
    id: "clean-pass",
    title: "Clean Candidate — Safe Promotion",
    description:
      "1,500 rows with overall improvement and zero statistically significant slice regressions under Benjamini–Hochberg FDR control.",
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
    <div className="space-y-8">
      <div>
        <p className="font-mono-tabular text-[11px] uppercase tracking-[0.18em] text-signal">
          [ 02 // Bundled Scenarios ]
        </p>
        <h2 className="font-display text-3xl font-semibold tracking-tight text-[#E9F0F6] mt-1.5">
          Synthetic test decks ready to run locally
        </h2>
        <p className="text-sm text-[#9BB0C5] mt-2 max-w-2xl">
          Every scenario executes the exact <code className="font-mono-tabular text-[#E9F0F6]">plimsoll</code>{" "}
          Python wheel inside your browser Web Worker. No server calls, no uploads.
        </p>
      </div>

      <div className="grid md:grid-cols-3 gap-5">
        {BUNDLED_EXAMPLES.map((ex, i) => {
          const Icon =
            ex.expectedVerdict === "PASS"
              ? CheckCircle2
              : ex.expectedVerdict === "WARN"
                ? AlertTriangle
                : XCircle;
          const badgeColor =
            ex.expectedVerdict === "PASS"
              ? "text-[#5EEAD4] bg-[#2DD4BF]/12 border-[#2DD4BF]/35"
              : ex.expectedVerdict === "WARN"
                ? "text-[#FCD34D] bg-[#F5B942]/12 border-[#F5B942]/35"
                : "text-[#FDA4AF] bg-[#FB7185]/12 border-[#FB7185]/35";
          const topBar =
            ex.expectedVerdict === "PASS"
              ? "from-[#2DD4BF]/70 to-transparent"
              : ex.expectedVerdict === "WARN"
                ? "from-[#F5B942]/70 to-transparent"
                : "from-[#FB7185]/70 to-transparent";

          return (
            <article
              key={ex.id}
              className="hull-panel p-6 flex flex-col justify-between gap-6 overflow-hidden hover:border-[rgba(148,184,218,0.3)] transition-colors"
            >
              <div className={`absolute top-0 left-0 right-0 h-[2px] bg-gradient-to-r ${topBar}`} />
              <div className="space-y-3">
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={`inline-flex items-center gap-1.5 font-mono-tabular text-[11px] font-medium px-2.5 py-0.5 rounded-full border ${badgeColor}`}
                  >
                    <Icon className="w-3.5 h-3.5" aria-hidden="true" />
                    Expected: {ex.expectedVerdict}
                  </span>
                  <span className="font-mono-tabular text-[11px] text-[#6E839B]">
                    0{i + 1}
                  </span>
                </div>
                <h3 className="font-display text-lg font-semibold text-[#E9F0F6] leading-snug">
                  {ex.title}
                </h3>
                <p className="text-sm text-[#9BB0C5] leading-relaxed">{ex.description}</p>
              </div>
              <button
                type="button"
                disabled={disabled}
                onClick={() => onLoadExample(ex)}
                data-testid={`load-example-${ex.id}`}
                className="btn-signal w-full min-h-[42px] inline-flex items-center justify-center gap-2 px-4 py-2 text-sm rounded-lg disabled:opacity-40 cursor-pointer"
              >
                <Play className="w-4 h-4" aria-hidden="true" />
                Load &amp; Run Scenario
              </button>
            </article>
          );
        })}
      </div>
    </div>
  );
}
