import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import "@testing-library/jest-dom/vitest";
import {
  applyColumnMappingToYaml,
  guessColumnMapping,
  LENIENT_POLICY_TEMPLATE,
  previewCsvBytes,
} from "../../src/utils/csvPreview";
import { ReportView } from "../../src/components/ReportView";
import type { ReportData } from "../../src/types/releasegate";

describe("csvPreview utilities", () => {
  it("parses headers, quoted commas, and auto-guesses columns", () => {
    const csv =
      'txn_id,region,label,baseline_pred,candidate_pred\ntx1,"APAC, East",1,1,0\ntx2,EU,0,0,0\n';
    const buf = new TextEncoder().encode(csv).buffer;
    const preview = previewCsvBytes(buf);
    expect(preview.headers).toEqual([
      "txn_id",
      "region",
      "label",
      "baseline_pred",
      "candidate_pred",
    ]);
    expect(preview.rows[0][1]).toBe("APAC, East");

    const guess = guessColumnMapping(preview.headers);
    expect(guess.id).toBe("txn_id");
    expect(guess.label).toBe("label");
    expect(guess.baseline_pred).toBe("baseline_pred");
    expect(guess.candidate_pred).toBe("candidate_pred");

    const updated = applyColumnMappingToYaml(LENIENT_POLICY_TEMPLATE, {
      ...guess,
      label: "is_fraud",
    });
    expect(updated).toContain("label: is_fraud");
  });
});

describe("ReportView accessibility and XSS safety", () => {
  it("escapes user-derived slice strings and renders verdict banner", () => {
    const mockReport: ReportData = {
      report_version: 1,
      verdict: "FAIL",
      summary: "FAIL: 1 rule(s) failed",
      overall: {
        metric: "accuracy",
        baseline: 0.91,
        candidate: 0.92,
        delta: 0.01,
        ci95: [0.0, 0.02],
        n: 1000,
      },
      rules: [
        {
          id: "slice-reg",
          type: "slice_delta",
          status: "fail",
          message: "Slice regressed",
          evidence_slices: ["s_1"],
          observed: -0.05,
          threshold: -0.02,
        },
      ],
      slices: [
        {
          id: "s_1",
          definition: "region == '<script>alert(1)</script>'",
          predicates: [],
          depth: 1,
          parents: [],
          n: 300,
          baseline: 0.9,
          candidate: 0.85,
          delta: -0.05,
          ci95: [-0.08, -0.02],
          p_raw: 0.001,
          p_adjusted: 0.005,
          test: "mcnemar_exact",
          b: 20,
          c: 5,
          classification: "regression",
          exploratory: false,
          protected: false,
        },
      ],
      latency: null,
      data_quality: { rows: 1000, rows_with_label: 1000, excluded_null_labels: 0, warnings: [] },
      effective_policy: { version: 1 },
      meta: {
        tool_version: "0.1.0",
        report_version: 1,
        data_hash: "sha256:abc",
        policy_hash: "sha256:def",
        random_seed: 1234,
        slices_tested: 1,
        slices_skipped_low_support: 0,
        runtime_seconds: 0.5,
        created_at: "2026-01-01T00:00:00Z",
      },
    };

    const { container } = render(
      <ReportView report={mockReport} exportsData={null} onRequestExports={() => {}} />
    );
    expect(screen.getByTestId("verdict-banner")).toHaveTextContent("Verdict: FAIL");
    expect(container.querySelector("script")).toBeNull();
  });
});
