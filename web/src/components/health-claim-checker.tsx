"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import { Modal } from "@/components/modal";
import { API_BASE } from "@/lib/api";
import {
  HEALTH_LABELS,
  splitStatements,
  checkedHealthResult,
} from "@/lib/health-check";
import { sourceLink } from "@/lib/claim-display";
import type { HealthCheckResult } from "@/lib/types";

export function HealthClaimChecker({
  initialText,
  onClose,
  onImage,
}: {
  initialText: string;
  onClose: () => void;
  onImage: (draft: string) => void;
}) {
  const [text, setText] = useState(initialText);
  const [statements, setStatements] = useState<string[]>([]);
  const [result, setResult] = useState<HealthCheckResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [elapsed, setElapsed] = useState(0);
  useEffect(() => {
    if (!busy) return;
    const start = Date.now();
    const timer = setInterval(
      () => setElapsed(Math.floor((Date.now() - start) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, [busy]);
  const pending = useRef<AbortController | null>(null);
  useEffect(
    () => () => {
      pending.current?.abort();
    },
    [],
  );
  function invalidate() {
    pending.current?.abort();
    pending.current = null;
    setBusy(false);
    setResult(null);
    setError("");
  }
  function prepare() {
    invalidate();
    const draft = splitStatements(text);
    setStatements(draft);
    if (draft.length > 3)
      setError("本次最多核对3条，请删减或合并，保留上下文条件。");
  }
  async function check() {
    invalidate();
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setElapsed(0);
    const deadline = setTimeout(() => controller.abort("timeout"), 30000);
    try {
      const response = await fetch(API_BASE + "/api/health-claims/check", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ statements }),
        signal: controller.signal,
      });
      if (!response.ok)
        throw Error(
          response.status === 429
            ? "当前请求较多，请稍后重试。"
            : response.status === 504
              ? "本次等待过久，请重试或减少说法数量。"
              : "核实服务暂时不可用，请稍后重试。",
        );
      const value = await response.json();
      if (value.schema_version !== "1.0" || !Array.isArray(value.items))
        throw Error();
      if (pending.current === controller) {
        setResult(checkedHealthResult(value));
      }
    } catch (failure) {
      if (controller.signal.reason === "timeout")
        setError("本次等待过久，尚未获得核实结果。内容已保留，可以重试。");
      else if (!controller.signal.aborted)
        setError(
          (failure instanceof Error ? failure.message : "本次核实未完成") +
            " 内容已保留，可以重试。未完成不表示说法正确。",
        );
    } finally {
      clearTimeout(deadline);
      if (pending.current === controller) {
        pending.current = null;
        setBusy(false);
      }
    }
  }
  return (
    <Modal title="核实一段健康说法" onClose={onClose}>
      <p>
        先确认你要核实的话，再和已收录的专题原文比较，包括高血压、2 型糖尿病、睡眠习惯和成人身体活动。只能核对资料是否支持说法，机器也可能误判。
      </p>
      <label className="mt-3 block font-semibold">
        待核实文字
        <textarea
          aria-label="待核实文字"
          value={text}
          maxLength={1800}
          rows={4}
          onChange={(e) => {
            invalidate();
            setStatements([]);
            setText(e.target.value);
          }}
          className="mt-1 w-full rounded-lg border border-[var(--line-strong)] p-3"
        />
      </label>
      <div className="my-3 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={prepare}
          disabled={!text.trim()}
          className="min-h-11 rounded-lg border px-3"
        >
          拆分并编辑待核实说法
        </button>
        <button
          type="button"
          onClick={() => onImage(text)}
          className="min-h-11 rounded-lg border px-3"
        >
          先从图片识别文字
        </button>
      </div>
      {statements.length > 0 ? (
        <p>
          按标点拆分仅是草稿。请保留“可能、通常、哪些人”等条件，确认每条意思完整后再核实。
        </p>
      ) : null}
      {statements.map((statement, index) => (
        <div key={index} className="my-3">
          <label className="block">
            说法 {index + 1}
            <textarea
              aria-label={"说法 " + (index + 1)}
              value={statement}
              maxLength={600}
              rows={2}
              onChange={(e) => {
                invalidate();
                setStatements((current) =>
                  current.map((s, i) => (i === index ? e.target.value : s)),
                );
              }}
              className="mt-1 w-full rounded-lg border border-[var(--line-strong)] p-2"
            />
          </label>
          <button
            type="button"
            className="min-h-11 px-2 text-[var(--danger)]"
            onClick={() => {
              invalidate();
              setStatements((current) => current.filter((_, i) => i !== index));
            }}
          >
            移除说法 {index + 1}
          </button>
        </div>
      ))}
      <p className="my-3 text-xs text-[var(--ink-soft)]">
        点击确认后，仅将确认的文字和匹配专题原文发送到后端及配置的模型服务；不发送聊天历史。关闭后清除本弹窗内容，不能撤回服务商已接收的数据。当前页面的普通问答不会因此自动开启核验。
      </p>
      {statements.length > 0 ? (
        <button
          type="button"
          disabled={
            busy ||
            statements.length > 3 ||
            statements.some((s) => !s.trim() || s.length > 600)
          }
          onClick={() => void check()}
          className="min-h-11 rounded-lg bg-[var(--primary)] px-4 text-white disabled:opacity-40"
        >
          {busy ? "正在核对专题原文…" : "确认说法并核实"}
        </button>
      ) : null}
      {busy ? (
        <button
          type="button"
          className="ml-2 min-h-11 rounded-lg border px-3"
          onClick={() => {
            invalidate();
            setError("本次已停止，尚未获得核实结果。");
          }}
        >
          停止核实
        </button>
      ) : null}
      {busy ? (
        <p role="status" className="mt-2">
          已等待 {elapsed}{" "}
          秒，正在比较本次专题原文；通常需要数秒至约25秒，可以停止。
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-3 text-[var(--danger)]">
          {error}
        </p>
      ) : null}
      {result ? (
        <section
          aria-label="健康说法核实结果"
          className="reading-content mt-4 space-y-4"
        >
          {result.message ? (
            <div
              role="alert"
              className="rounded-lg bg-[var(--danger-soft)] p-3"
            >
              <ReactMarkdown>{result.message}</ReactMarkdown>
            </div>
          ) : null}
          <p>{result.notice}</p>
          <p className="text-xs">{result.scope}</p>
          {result.items.map((item) => (
            <article
              key={item.id}
              className="rounded-xl border border-[var(--line)] p-3"
            >
              <p className="font-semibold">待核实 · {item.statement}</p>
              <p className="my-2 font-semibold text-[var(--primary)]">
                {HEALTH_LABELS[item.status] || HEALTH_LABELS.unverified}
              </p>
              <p>{item.reason}</p>
              {item.coverage_notes?.map((note) => (
                <p key={note} className="mt-2 text-sm">
                  {note}
                </p>
              ))}
              {item.next_step ? (
                <p className="mt-2 text-sm">下一步 · {item.next_step}</p>
              ) : null}
              {item.comparisons.map(({ source, verification }) => (
                <details
                  key={source.id}
                  className="mt-3 border-t border-[var(--line)] pt-2"
                >
                  <summary className="min-h-11 cursor-pointer">
                    查看比较原文 · {source.location.section || source.id} ·{" "}
                    {HEALTH_LABELS[verification.status]}
                  </summary>
                  <p>{verification.rationale}</p>
                  {verification.quote ? (
                    <blockquote className="my-2 border-l-2 pl-3">
                      {verification.quote.text}
                    </blockquote>
                  ) : null}
                  <p className="my-2 break-words">{source.excerpt}</p>
                  <p>
                    {source.metadata.title} · {source.metadata.version}
                  </p>
                  {sourceLink(source.metadata.url) ? (
                    <a
                      className="inline-flex min-h-11 items-center text-[var(--primary)] underline"
                      href={sourceLink(source.metadata.url)!}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      打开原始出处
                    </a>
                  ) : null}
                  <p className="text-xs">
                    Source:
                    {source.metadata.institution || "机构未提供"}。原文可通过出处链接免费查阅；引用不代表来源机构或美国政府认可本产品。未完成医学专业复核。
                  </p>
                </details>
              ))}
            </article>
          ))}
        </section>
      ) : null}
    </Modal>
  );
}
