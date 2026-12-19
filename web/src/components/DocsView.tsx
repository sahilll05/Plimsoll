import { Fragment, useState, type ReactNode } from "react";
import { motion, AnimatePresence } from "framer-motion";
import policyRefRaw from "../../../docs/policy-reference.md?raw";
import statsDocRaw from "../../../docs/statistics.md?raw";
import limitationsRaw from "../../../docs/limitations.md?raw";

const EASE = [0.22, 1, 0.36, 1] as const;

const DOC_TABS = [
  { id: "policy", label: "Policy Reference", num: "01", content: policyRefRaw },
  { id: "stats", label: "Statistical Methodology", num: "02", content: statsDocRaw },
  { id: "limits", label: "Known Limitations", num: "03", content: limitationsRaw },
] as const;

function renderInline(text: string): ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={idx}
          className="font-mono-tabular text-[0.86em] px-1.5 py-0.5 rounded bg-[#09090B] border border-[#27272A] text-[#FB923C]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith("**") && part.endsWith("**")) {
      return (
        <strong key={idx} className="font-semibold text-[#FAFAFA]">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

function SafeMarkdown({ content }: { content: string }) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (line.trim().startsWith("```")) {
      const lang = line.trim().slice(3).trim();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].trim().startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      blocks.push(
        <div key={`code-${i}`} className="rounded-lg overflow-hidden border border-[#27272A] bg-[#09090B]">
          {lang && (
            <div className="px-3.5 py-1.5 border-b border-[#27272A] bg-[#141418] font-mono-tabular text-[10px] uppercase tracking-[0.12em] text-[#71717A]">
              {lang}
            </div>
          )}
          <pre className="p-4 overflow-x-auto font-mono-tabular text-xs leading-relaxed text-[#D4D4D8]">
            {codeLines.join("\n")}
          </pre>
        </div>
      );
      continue;
    }

    if (line.trim().startsWith("|") && i + 1 < lines.length && /^\|[\s:-]+\|/.test(lines[i + 1].trim())) {
      const header = line
        .trim()
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(
          lines[i]
            .trim()
            .slice(1, -1)
            .split("|")
            .map((c) => c.trim())
        );
        i++;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="overflow-x-auto rounded-lg border border-[#27272A] bg-[#09090B]">
          <table className="w-full text-sm text-left border-collapse">
            <thead className="bg-[#141418] border-b border-[#27272A] text-xs font-mono-tabular text-[#A1A1AA]">
              <tr>
                {header.map((cell, ci) => (
                  <th key={ci} className="py-2.5 px-3 font-medium">
                    {renderInline(cell)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1E1E22]">
              {rows.map((row, ri) => (
                <tr key={ri}>
                  {row.map((cell, ci) => (
                    <td key={ci} className="py-2.5 px-3 text-xs text-[#D4D4D8]">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    if (line.startsWith("### ")) {
      blocks.push(
        <h3 key={`h3-${i}`} className="font-display text-base font-semibold text-[#FAFAFA] pt-3">
          {renderInline(line.slice(4))}
        </h3>
      );
      i++;
      continue;
    }
    if (line.startsWith("## ")) {
      blocks.push(
        <h2
          key={`h2-${i}`}
          className="font-display text-xl font-semibold text-[#FAFAFA] pt-4 pb-1.5 border-b border-[#27272A]"
        >
          {renderInline(line.slice(3))}
        </h2>
      );
      i++;
      continue;
    }
    if (line.startsWith("# ")) {
      blocks.push(
        <h1
          key={`h1-${i}`}
          className="font-display text-2xl sm:text-3xl font-semibold tracking-tight text-[#FAFAFA]"
        >
          {renderInline(line.slice(2))}
        </h1>
      );
      i++;
      continue;
    }

    if (/^(\d+\.\s+|-\s+|\*\s+)/.test(line.trim())) {
      const isOrdered = /^\d+\./.test(line.trim());
      const items: string[] = [];
      while (i < lines.length && /^(\d+\.\s+|-\s+|\*\s+)/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^(\d+\.\s+|-\s+|\*\s+)/, ""));
        i++;
      }
      const ListTag = isOrdered ? "ol" : "ul";
      blocks.push(
        <ListTag
          key={`list-${i}`}
          className={`space-y-2 pl-5 text-sm text-[#D4D4D8] leading-relaxed ${
            isOrdered ? "list-decimal" : "list-disc"
          }`}
        >
          {items.map((item, idx) => (
            <li key={idx} className="marker:text-[#F97316]">
              {renderInline(item)}
            </li>
          ))}
        </ListTag>
      );
      continue;
    }

    if (line.trim() === "") {
      i++;
      continue;
    }

    const pLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !lines[i].startsWith("#") &&
      !lines[i].trim().startsWith("```") &&
      !lines[i].trim().startsWith("|") &&
      !/^(\d+\.\s+|-\s+|\*\s+)/.test(lines[i].trim())
    ) {
      pLines.push(lines[i].trim());
      i++;
    }
    blocks.push(
      <p key={`p-${i}`} className="text-sm text-[#A1A1AA] leading-relaxed">
        {renderInline(pLines.join(" "))}
      </p>
    );
  }

  return <div className="space-y-4">{blocks}</div>;
}

export function DocsView() {
  const [active, setActive] = useState<(typeof DOC_TABS)[number]["id"]>("policy");
  const current = DOC_TABS.find((t) => t.id === active) ?? DOC_TABS[0];

  return (
    <div className="space-y-6">
      <div>
        <p className="font-mono-tabular text-[11px] uppercase tracking-[0.18em] text-[#F97316]">
          [ 03 // Reference Manual ]
        </p>
        <h2 className="font-display text-3xl font-semibold tracking-tight text-[#FAFAFA] mt-1.5">
          Methodology, policy schema &amp; known limits
        </h2>
      </div>

      <div className="hull-panel p-5 sm:p-7 space-y-6">
        <div
          className="flex flex-wrap gap-2 border-b border-[#27272A] pb-4"
          role="tablist"
          aria-label="Documentation sections"
        >
          {DOC_TABS.map((tab) => {
            const isActive = active === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={isActive}
                onClick={() => setActive(tab.id)}
                className={`relative px-3.5 py-2 text-sm font-medium rounded-md transition cursor-pointer ${
                  isActive ? "text-[#FAFAFA]" : "text-[#A1A1AA] hover:text-[#FAFAFA] hover:bg-[#18181B]"
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="doc-tab-pill"
                    transition={{ duration: 0.2, ease: EASE }}
                    className="absolute inset-0 rounded-md bg-[#18181B] border border-[#3F3F46]"
                  />
                )}
                <span className="relative z-10 inline-flex items-center gap-2">
                  <span className="font-mono-tabular text-[11px] text-[#F97316]">{tab.num}</span>
                  {tab.label}
                </span>
              </button>
            );
          })}
        </div>

        <AnimatePresence mode="wait">
          <motion.div
            key={current.id}
            initial={{ opacity: 0, y: 6 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -4 }}
            transition={{ duration: 0.18, ease: EASE }}
          >
            <SafeMarkdown content={current.content} />
          </motion.div>
        </AnimatePresence>
      </div>
    </div>
  );
}
