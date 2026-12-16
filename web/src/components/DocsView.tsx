import policyRefRaw from "../../../docs/policy-reference.md?raw";
import statsDocRaw from "../../../docs/statistics.md?raw";
import limitationsRaw from "../../../docs/limitations.md?raw";
import { useState } from "react";

const DOC_TABS = [
  { id: "policy", label: "Policy Reference", content: policyRefRaw },
  { id: "stats", label: "Statistical Methodology", content: statsDocRaw },
  { id: "limits", label: "Known Limitations", content: limitationsRaw },
] as const;

export function DocsView() {
  const [active, setActive] = useState<(typeof DOC_TABS)[number]["id"]>("policy");
  const current = DOC_TABS.find((t) => t.id === active) ?? DOC_TABS[0];

  return (
    <div className="bg-white border border-slate-200 rounded-lg p-5 space-y-4">
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3" role="tablist">
        {DOC_TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={active === tab.id}
            onClick={() => setActive(tab.id)}
            className={`px-3 py-1.5 text-sm font-medium rounded-md ${
              active === tab.id
                ? "bg-slate-900 text-white"
                : "bg-slate-100 text-slate-700 hover:bg-slate-200"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <pre className="whitespace-pre-wrap font-sans text-sm text-slate-800 leading-relaxed">
        {current.content}
      </pre>
    </div>
  );
}
