import { BookOpen, CircleHelp } from "lucide-react";

import { answerGuidance, evidenceSummary } from "@/lib/answer-trust";
import type { AgentResponse } from "@/lib/types";

export function AnswerNotice({response}: {response: AgentResponse}) {
  const guidance = answerGuidance(response);
  const materials = evidenceSummary(response);
  if (guidance.kind === "emergency") {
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
          <span><strong className="font-semibold">{materials.title}</strong> · 结论与原文的对应关系尚未逐项核验。</span>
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
