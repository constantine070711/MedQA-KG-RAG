"use client";

import { useState } from "react";
import { Modal } from "@/components/modal";

export function ConsultationChecklist({
  question,
  onClose,
}: {
  question: string;
  onClose: () => void;
}) {
  const [facts, setFacts] = useState("");
  const [medicines, setMedicines] = useState("");
  const [questions, setQuestions] = useState(
    "我需要补充哪些信息？\n哪些情况需要及时就医？\n如果涉及药物，有哪些注意事项需要医生或药师确认？",
  );
  const [copied, setCopied] = useState("");
  const report = [
    "就医 / 药师沟通清单",
    "原始问题（用户输入，尚未核实）：",
    question,
    "本人补充（未经系统核实）：",
    facts || "未填写",
    "已用药与过敏情况（用户自述，待确认）：",
    medicines || "未填写",
    "准备询问专业人员：",
    questions,
    "这份清单不提供诊断或个人用药方案。急症请立即求助。",
  ].join("\n");
  async function copy() {
    try {
      await navigator.clipboard.writeText(report);
      setCopied("已复制，请再次检查个人信息。");
    } catch {
      setCopied("复制失败，可展开清单预览，手动选择文字复制。");
    }
  }
  return (
    <Modal title="就医与药师沟通清单" onClose={onClose}>
      <p>
        仅帮你整理要说的话。原始问题和你补充的内容都是用户自述，尚未核实，不会自动从
        AI 回答推断病情。
      </p>
      <p className="mt-3 rounded-lg bg-[var(--surface-muted)] p-3">
        原始问题 · {question}
      </p>
      <label className="mt-3 block">
        需要说明的情况（用户补充）
        <textarea
          aria-label="需要说明的情况"
          value={facts}
          onChange={(e) => setFacts(e.target.value)}
          maxLength={2000}
          rows={3}
          placeholder="例如发生时间、持续多久、已有检查；不确定的地方写明不确定"
          className="mt-1 w-full rounded-lg border border-[var(--line-strong)] p-2"
        />
      </label>
      <label className="mt-3 block">
        已用药与过敏情况（待专业确认）
        <textarea
          aria-label="已用药与过敏情况"
          value={medicines}
          onChange={(e) => setMedicines(e.target.value)}
          maxLength={1000}
          rows={2}
          className="mt-1 w-full rounded-lg border border-[var(--line-strong)] p-2"
        />
      </label>
      <label className="mt-3 block">
        准备询问的问题（可编辑）
        <textarea
          aria-label="准备询问的问题"
          value={questions}
          onChange={(e) => setQuestions(e.target.value)}
          maxLength={2000}
          rows={4}
          className="mt-1 w-full rounded-lg border border-[var(--line-strong)] p-2"
        />
      </label>
      <p className="text-xs text-[var(--ink-soft)]">
        仅在当前弹窗编辑，不上传这些补充内容；关闭后清除。复制到其他应用后由该应用处理。出现急症请立即拨打
        120（中国大陆）。
      </p>
      <details className="mt-3">
        <summary>清单预览（可手动复制）</summary>
        <textarea
          aria-label="沟通清单预览"
          readOnly
          value={report}
          rows={8}
          className="mt-2 w-full rounded-lg border p-2"
        />
      </details>
      <button
        type="button"
        onClick={() => void copy()}
        className="mt-3 rounded-lg bg-[var(--primary)] px-4 text-white"
      >
        复制沟通清单
      </button>
      <p role="status">{copied}</p>
    </Modal>
  );
}
