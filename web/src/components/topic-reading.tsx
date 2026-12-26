"use client";

import { useEffect, useState } from "react";
import type { Excerpt } from "./reading-desk";
import { API_BASE } from "@/lib/api";
import { sourceLink } from "@/lib/claim-display";
import type { TopicReadingData } from "@/lib/types";

export function TopicReading({
  question,
  onSpeak,
  onStop,
  speechSupported,
  speaking, excerpts, onExcerpt, onAsk, busy,
}: {
  excerpts: Excerpt[];
  onExcerpt: (item: Excerpt) => void;
  onAsk: (text: string) => void;
  busy: boolean;
  question: string;
  onSpeak: (text: string) => void;
  onStop: () => void;
  speechSupported: boolean;
  speaking: boolean;
}) {
  const [data, setData] = useState<TopicReadingData | null>(null);
  const [error, setError] = useState(false);
  const [detail, setDetail] = useState(false);
  const [expanded, setExpanded] = useState<string[]>([]);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => {
      controller.abort();
      setError(true);
    }, 12000);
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
      })
      .finally(() => window.clearTimeout(timeout));
    return () => { window.clearTimeout(timeout); controller.abort(); };
  }, [question, attempt]);
  if (error)
    return (
      <p role="status" className="mt-3 text-sm">
        专题资料暂未加载。
        <button
          type="button"
          className="min-h-11 px-2 underline"
          onClick={() => { setError(false); setAttempt((v) => v + 1); }}
        >
          重试加载专题资料
        </button>
      </p>
    );
  if (!data)
    return (
      <section
        aria-label="配套专题 · 通俗说明与原文"
        aria-busy="true"
        className="topic-reading topic-reading-loading mt-4"
      >
        <h3 role="status">正在加载专题说明…</h3>
        <div className="topic-reading-skeleton" aria-hidden="true">
          <span />
          <span />
          <span />
        </div>
        <p className="topic-reading-loading-note">简明说明加载后会显示在这里，下面仍可阅读本次回答。</p>
      </section>
    );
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
      className="reading-content topic-reading mt-4"
    >
      <h3>配套专题 · 通俗说明与原文</h3>
      {data.coverage_notes?.map((note) => (
        <p key={note} className="my-2 text-sm">
          {note}
        </p>
      ))}
      <div className="topic-reading-controls">
        {[false, true].map((value) => (
          <button
            type="button"
            key={String(value)}
            aria-pressed={detail === value}
            onClick={() => {
              onStop();
              setExpanded([]);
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
          <ol className="desk-facts">
            {topic.facts.map((fact, index) => {
              const key = JSON.stringify([topic.id, fact.id, topic.source.version]);
              const open = expanded.includes(key);
              const saved = excerpts.some(entry => entry.key === key);
              const item: Excerpt = {
                key, title: topic.title, explanation: fact.explanation,
                quote: fact.quote, scope: topic.scope,
                source: [topic.source.institution, topic.source.version, fact.section, fact.id].filter(Boolean).join(" · "),
                url: sourceLink(topic.source.url) || undefined,
              };
              return (
                <li key={key} tabIndex={-1} data-excerpt-key={key}>
                  <span aria-hidden="true">{String(index+1).padStart(2,"0")}</span>
                  <div>
                    <p>{fact.explanation}</p>
                    <div className="desk-fact-actions">
                      {!detail && <button type="button" aria-expanded={open} onClick={() => setExpanded(prev =>
                        open ? prev.filter(id => id !== key) : [...prev, key])}>{open ? "收起原文" : "对照原文"}</button>}
                      <button type="button" aria-pressed={saved} onClick={() => onExcerpt(item)}>{saved ? "✓ 已摘记" : "摘记"}</button>
                      <button type="button" disabled={busy} onClick={() => onAsk(fact.explanation)}>追问这句 ↗</button>
                    </div>
                    {detail || open ? (
                      <div className="desk-original">
                        <blockquote lang={/[\u3400-\u9fff]/.test(fact.quote) ? "zh-CN" : "en"}>{fact.quote}</blockquote>
                        {item.url ? <a href={item.url} target="_blank" rel="noopener noreferrer">{item.source} ↗</a> : <small>{item.source}</small>}
                      </div>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
          <p className="desk-scope">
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
        专题说明独立于 AI 回答，不能据此认定回答已经核实。原文可通过出处链接查阅；说明由项目整理，外文译文并非官方译文，未完成医学专业复核。引用不代表来源机构认可本产品。
      </p>
    </section>
  );
}
