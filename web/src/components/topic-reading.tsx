"use client";

import { useEffect, useState } from "react";
import { API_BASE } from "@/lib/api";
import { sourceLink } from "@/lib/claim-display";
import type { TopicReadingData } from "@/lib/types";

export function TopicReading({
  question,
  onSpeak,
  onStop,
  speechSupported,
  speaking,
}: {
  question: string;
  onSpeak: (text: string) => void;
  onStop: () => void;
  speechSupported: boolean;
  speaking: boolean;
}) {
  const [data, setData] = useState<TopicReadingData | null>(null);
  const [error, setError] = useState(false);
  const [detail, setDetail] = useState(false);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    fetch(API_BASE + "/api/topics", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
      signal: controller.signal,
    })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((value) => {
        if (
          value.schema_version !== "1.0" ||
          !Array.isArray(value.topics) ||
          !Array.isArray(value.relations)
        )
          throw Error();
        if (!controller.signal.aborted) {
          setData(value);
          setError(false);
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) setError(true);
      });
    return () => controller.abort();
  }, [question, attempt]);
  if (error)
    return (
      <p role="status" className="mt-3 text-sm">
        专题资料暂未加载。
        <button
          type="button"
          className="min-h-11 px-2 underline"
          onClick={() => setAttempt((v) => v + 1)}
        >
          重试加载专题资料
        </button>
      </p>
    );
  if (!data) return null;
  if (!data.topics.length)
    return data.coverage_notes?.length ? (
      <aside
        aria-label="专题覆盖提醒"
        className="mt-3 rounded-lg bg-[var(--caution-soft)] p-3 text-sm"
      >
        {data.coverage_notes.map((note) => (
          <p key={note}>{note}</p>
        ))}
      </aside>
    ) : null;
  const text = data.topics
    .map((topic) =>
      [
        topic.title,
        ...topic.facts.map((f) => f.explanation),
        topic.scope,
        "中文解释由项目整理，未完成医学专业复核。",
      ].join("。"),
    )
    .join("。");
  return (
    <section
      aria-label="专题通俗说明与关系"
      className="reading-content mt-4 rounded-xl border border-[var(--line)] bg-[var(--surface-raised)] p-4"
    >
      <h3 className="font-semibold">配套专题 · 通俗说明与原文</h3>
      {data.coverage_notes?.map((note) => (
        <p key={note} className="my-2 text-sm">
          {note}
        </p>
      ))}
      <p className="my-2 text-sm text-[var(--ink-soft)]">
        以下是专题资料说明，独立于上方AI回答；不表示AI回答已经核实，也不判断个人病情。
      </p>
      <div className="my-3 flex flex-wrap gap-2">
        {[false, true].map((value) => (
          <button
            type="button"
            key={String(value)}
            aria-pressed={detail === value}
            onClick={() => {
              onStop();
              setDetail(value);
            }}
            className={
              "min-h-11 rounded-lg border px-3 " +
              (detail === value
                ? "bg-[var(--primary-soft)] text-[var(--primary)]"
                : "")
            }
          >
            {value ? "详细资料与原文" : "简明说明"}
          </button>
        ))}
        <button
          type="button"
          disabled={!speechSupported}
          onClick={() => {
            if (speaking) onStop();
            else
              onSpeak(
                detail
                  ? data.topics
                      .map((t) =>
                        [
                          t.title,
                          ...t.facts.map(
                            (f) => f.explanation + "。原文：" + f.quote,
                          ),
                          t.scope,
                        ].join("。"),
                      )
                      .join("。")
                  : text,
              );
          }}
          className="min-h-11 rounded-lg border px-3 disabled:opacity-40"
        >
          {speaking ? "停止专题朗读" : detail ? "朗读详细资料" : "朗读简明说明"}
        </button>
      </div>
      {!speechSupported ? (
        <p className="text-sm">当前浏览器不支持朗读，仍可阅读和调整字号。</p>
      ) : null}
      {data.topics.map((topic) => (
        <article key={topic.id} className="my-4">
          <h4 className="font-semibold">{topic.title}</h4>
          <ul className="ml-5 list-disc">
            {topic.facts.map((fact) => (
              <li key={fact.id} className="my-3">
                <p>{fact.explanation}</p>
                {detail ? (
                  <div className="mt-2 rounded-lg border border-[var(--line)] p-3">
                    <p className="text-sm">
                      原文 · {fact.section} · {fact.id}
                    </p>
                    <blockquote className="mt-2 break-words" lang={/[\u3400-\u9fff]/.test(fact.quote) ? "zh-CN" : "en"}>
                      {fact.quote}
                    </blockquote>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
          <p className="my-2 rounded-lg bg-[var(--caution-soft)] p-3">
            适用限制 · {topic.scope}
          </p>
          <p className="text-sm">
            {topic.source.institution} · {topic.source.version}
          </p>
          {sourceLink(topic.source.url) ? (
            <a
              href={sourceLink(topic.source.url)!}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center text-[var(--primary)] underline"
            >
              查看{topic.title}原始出处
            </a>
          ) : null}
        </article>
      ))}
      {data.relations.length ? (
        <div
          aria-label="有出处的医学关系"
          className="border-t border-[var(--line)] pt-3"
        >
          <h4 className="font-semibold">相关关系 · 如何理解</h4>
          {data.relations.map((relation) => (
            <details
              key={relation.fact_id}
              className="my-3 rounded-lg border border-[var(--line)] p-3"
            >
              <summary className="min-h-11 cursor-pointer font-semibold">
                {relation.subject} → {relation.object} ·{" "}
                {relation.relation === "INCREASES_RISK_OF"
                  ? "风险增加"
                  : relation.relation === "INVOLVES_MECHANISM" ? "一般机制" : relation.relation}
              </summary>
              <p>{relation.meaning}</p>
              <blockquote className="my-2 break-words" lang={/[\u3400-\u9fff]/.test(relation.quote) ? "zh-CN" : "en"}>
                {relation.quote}
              </blockquote>
              <p className="text-sm">
                {relation.source.title} · {relation.section} ·{" "}
                {relation.source.version}
              </p>
              {sourceLink(relation.source.url) ? (
                <a
                  href={sourceLink(relation.source.url)!}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex min-h-11 items-center underline"
                >
                  查看关系原文出处
                </a>
              ) : null}
            </details>
          ))}
        </div>
      ) : null}
      <p className="text-sm text-[var(--ink-soft)]">
        来源机构见各专题。原文可通过出处链接查阅；说明由项目整理，外文译文并非官方译文，未完成医学专业复核。引用不代表来源机构认可本产品。
      </p>
    </section>
  );
}
