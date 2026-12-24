import { BookOpen, CircleHelp } from "lucide-react";

import { answerGuidance, evidenceSummary } from "@/lib/answer-trust";
import type { AgentResponse } from "@/lib/types";
import { claimCoverage } from "@/lib/claim-display";

export function AnswerNotice({response}: {response: AgentResponse}) {
  const guidance = answerGuidance(response);
  const materials = evidenceSummary(response);
  const coverage = claimCoverage(response);
  if (guidance.kind === "emergency" || response.domain === "general") {
    return null;
  }
  const limited = ["boundary", "limited", "error"].includes(guidance.kind);
  return (
    <section
      aria-label="回答参考说明"
      className={
        "mt-3 rounded-xl border px-3 py-3 text-xs leading-6 " +
        (limited
          ? "border-[var(--line-strong)] bg-[var(--caution-soft)] text-[var(--ink)]"
          : "border-[var(--line)] bg-[var(--surface-muted)] text-[var(--ink-soft)]")
      }
    >
      {materials.state !== "not-run" ? (
        <p className="flex items-start gap-2">
          <BookOpen className="mt-1 size-3.5 shrink-0" aria-hidden="true" />
          <span><strong className="font-semibold">{materials.title}</strong> · {coverage.checked ? "已有机器核验记录，可逐条查看摘录和理由，仍需人工核对。" : "结论与原文的对应关系尚未逐项核验。"}</span>
        </p>
      ) : null}
      <p className="flex items-start gap-2">
        <CircleHelp className="mt-1 size-3.5 shrink-0" aria-hidden="true" />
        <span>{guidance.detail}</span>
      </p>
      <p className="mt-1">{guidance.nextStep}</p>
    </section>
  );
}
