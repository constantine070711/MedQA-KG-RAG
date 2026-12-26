"use client";

import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowUpRight, Copy, Trash2, X } from "lucide-react";

export type Excerpt = {
  turnId?: string;
  key: string;
  title: string;
  explanation: string;
  quote: string;
  source: string;
  url?: string;
  scope: string;
};

export function DeskMark() {
  return (
    <svg width="36" height="36" viewBox="0 0 40 40" aria-hidden="true" className="desk-mark">
      <rect x="2" y="2" width="36" height="36" rx="12" fill="currentColor" />
      <path d="M9.5 11.5c4.3-.2 7.8 1 10.5 3.7v15.4c-2.8-2.4-6.3-3.5-10.5-3.2z" fill="#fffdf6" />
      <path d="M30.5 11.5c-4.3-.2-7.8 1-10.5 3.7v15.4c2.8-2.4 6.3-3.5 10.5-3.2z" fill="#f5f2ff" />
      <path d="M20 15.2v15.4" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
      <path d="M13 17.5c2 .1 3.7.6 5.1 1.5m-5.1 3c2 .1 3.7.6 5.1 1.5m8.9-6c-2 .1-3.7.6-5.1 1.5m5.1 3c-2 .1-3.7.6-5.1 1.5" stroke="#aaa5e8" strokeWidth="1.1" strokeLinecap="round" />
      <path d="M30.5 7.5v4m-2-2h4" stroke="#ff9a62" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function DeskIllustration() {
  return (
    <svg className="desk-art" viewBox="0 0 344 182" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="paperfold">
          <stop stopColor="#fffefa"/><stop offset=".78" stopColor="#f6f2e9"/><stop offset="1" stopColor="#cec9ee"/>
        </linearGradient>
        <linearGradient id="cover" x2=".6" y2="1">
          <stop stopColor="#9293ff"/><stop offset="1" stopColor="#4944bd"/>
        </linearGradient>
        <pattern width="4" height="4" patternUnits="userSpaceOnUse" id="bookdots">
          <circle cx="1" cy="1" r=".65" fill="#383378" opacity=".32"/>
        </pattern>
      </defs>
      <ellipse cx="182" cy="162" rx="137" ry="10" fill="#e7e5dc"/>
      <circle cx="218" cy="77" r="68" fill="#ffce77"/>
      <path d="M150 77a68 68 0 0 0 136 0" fill="url(#bookdots)"/>
      <path d="M36 82C15 31 269-1 316 81c24 43-111 84-199 72" stroke="#7473c7" strokeWidth="1.4" strokeDasharray="3 5"/>
      <g stroke="#272558" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round">
        <path d="M44 78l105 19 110-29 45 67-112 31q-10 10-24 1L64 146z" fill="url(#cover)"/>
        <path d="M56 79l95 18 102-21 40 54-105 31q-10 6-19 1L68 141z" fill="#e2e0fb"/>
        <path d="M54 70q58-4 96 22 40-33 103-29l37 62q-59 3-111 34-50-25-112-23z" fill="#fffdf6"/>
        <path d="M150 92Q123 52 63 44l9 79q63 5 107 36z" fill="url(#paperfold)"/>
        <path d="M150 92q16-44 84-55l44 79q-73 7-99 43z" fill="#fffefa"/>
        <path d="M190 143q28-27 80-32M83 115q45 6 78 28" stroke="#c4bfed" strokeWidth="1.4"/>
        <path d="M82 64q30 6 50 26m-48-14q31 8 54 27m-52-14q28 7 45 22m-43-10 23 9" stroke="#8886ba" strokeWidth="2.4"/>
        <path d="M197 138l15 30 5-12 12 4-15-31z" fill="#ff8155"/>
        <path d="M173 115Q163 68 124 25q-9 44 49 90" fill="#93cbb7"/>
        <path d="M168 96l-35-52m34 43 6-44" stroke="#24695a"/>
        <path d="M170 70q-13-34 16-57 13 38-16 57z" fill="#3c9580"/>
        <g transform="rotate(-20 221 76)">
          <path d="M246 103l30 38" strokeWidth="12"/>
          <path d="M246 103l30 38" stroke="#7567da" strokeWidth="7"/>
          <circle cx="222" cy="75" r="38" fill="#615acc"/>
          <circle cx="222" cy="75" r="31" fill="#d9f0e9"/>
          <path d="M200 70q5-17 24-18" stroke="white" strokeWidth="5"/>
          <path d="M204 82h11l6-14 5 20 5-10h9" strokeWidth="3.5" stroke="#363378"/>
        </g>
        <path d="M47 31q1 13 13 15-12 3-13 15-2-12-13-15 11-2 13-15z" fill="#ffb14d"/>
        <path d="M302 32v16m-8-8h16M29 116l-9 5m14 2-3 9M101 20l-3-10"/>
        <circle cx="319" cy="112" r="5" fill="#fe855c"/>
      </g>
    </svg>
  );
}

function Spot({ index }: { index: number }) {
  const figures = [
    <g key="cold" transform="rotate(9 36 36)">
      <rect x="16" y="5" width="41" height="61" rx="7" fill="#80bfb3"/>
      <rect x="11" y="5" width="40" height="61" rx="7" fill="#fffdf3"/>
      <path d="M11 29h46m-37-9v4m0 11v11M18 66v3m28-3v3"/>
      <path d="M36 12v12m-5-9 10 6m0-6-10 6" stroke="#408878"/>
      <path d="M40 44l8-3 3 11-8 3z" fill="#ffb654"/>
    </g>,
    <g key="salt" transform="rotate(-23 36 36)">
      <path d="M23 22Q7 2 44 7q13 2 5 15z" fill="#a7a5eb"/>
      <path d="M22 20h28l6 36q1 10-20 10T16 56z" fill="#fffdf3"/>
      <path d="M19 44q10-9 17-3t17-2l3 18q-2 8-20 8t-20-8z" fill="#f8cc73"/>
      <path d="M29 12h1m9 1h1m-8 3h1M25 28l-1 8m3 14h1m7 5h1m8-7h1" strokeWidth="3"/>
    </g>,
    <g key="clock" transform="rotate(-9 36 36)">
      <path d="M15 22C-4 14 18-4 27 9zm42 0C76 14 54-4 45 9zM22 54l-6 12m34-12 6 12" fill="#ff965e" strokeWidth="3"/>
      <circle cx="36" cy="37" r="26" fill="#a299eb"/><circle cx="36" cy="37" r="21" fill="#fffdf3"/>
      <path d="M36 23v15l10 5" strokeWidth="3"/><circle cx="36" cy="37" r="2" fill="#302950"/>
    </g>,
    <g key="heart" transform="rotate(8 36 36)">
      <path d="M36 64Q-7 35 12 15q12-12 24 2 15-14 26 0 14 19-26 47z" fill="#fc906b"/>
      <path d="M5 37h21l6-13 8 23 5-12h21" strokeWidth="3"/>
      <path d="M17 22q3-6 9-5" stroke="white" strokeWidth="4"/>
    </g>,
  ];
  return <svg viewBox="0 0 72 72" stroke="#2c2b48" fill="none" strokeWidth="2.3" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{figures[index]}</svg>;
}

export function QuestionShelf({ examples, onAsk, disabled }: {
  examples: readonly { question: string; keyPoint: string }[];
  onAsk: (question: string) => void;
  disabled: boolean;
}) {
  return (
    <section className="desk-shelf" aria-label="问题示例">
      <h2>试试这些问题</h2>
      <div>
        {examples.map(({ question, keyPoint }, i) => (
          <button type="button" disabled={disabled} key={question} onClick={() => onAsk(question)}>
            <span>{keyPoint.split(" · ")[0]} <ArrowUpRight size={17}/></span>
            <b>{question}</b>
            <Spot index={i}/>
          </button>
        ))}
      </div>
    </section>
  );
}

export function DeskDialog({ title, onClose, children, sheet = false }: {
  title: string; onClose: () => void; children: ReactNode; sheet?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const element = dialog.current;
    element?.showModal();
    return () => element?.close();
  }, []);
  return (
    <dialog ref={dialog} aria-label={title} className={sheet ? "desk-dialog desk-sheet" : "desk-dialog"}
      onCancel={onClose} onClick={event => { if (event.target === event.currentTarget) onClose(); }}>
      <div>
        {!sheet && <header><h2>{title}</h2><button type="button" aria-label="关闭" onClick={onClose}><X size={20}/></button></header>}
        {children}
      </div>
    </dialog>
  );
}

export function Notebook({ items, onRemove, onReturn }: {
  items: Excerpt[];
  onRemove: (item: Excerpt) => void;
  onReturn: (item: Excerpt) => void;
}) {
  const [status, setStatus] = useState("");
  async function copy() {
    const text = items.map(item => [
      item.title, item.explanation, "适用范围 · "+item.scope, "原文 · "+item.quote, item.source, item.url
    ].filter(Boolean).join("\n")).join("\n\n");
    try {
      await navigator.clipboard.writeText(text+"\n\n中文说明由项目整理，未完成医学专业复核。仅供学习，不用于个人诊疗。");
      setStatus("已复制摘记和出处");
    } catch { setStatus("无法访问剪贴板，可选中文字复制。"); }
  }
  return (
    <div className="desk-notes">
      <p>摘记保留在当前页面，刷新或清空会话后消失。</p>
      {!items.length ? <h3>读到想保留的专题说明，点旁边的「摘记」。</h3> :
        <>
          <button type="button" className="desk-accent" onClick={copy}><Copy size={16}/>复制全部与出处</button>
          <span role="status">{status}</span>
          {items.map(item => <article key={item.key}>
            <div><h3>{item.title}</h3><button type="button" aria-label={"移除摘记 "+item.title} onClick={() => {setStatus(""); onRemove(item);}}><Trash2 size={16}/></button></div>
            <p>{item.explanation}</p>
            <p className="desk-scope">适用范围 · {item.scope}</p>
            <blockquote>{item.quote}</blockquote>
            {item.url ? <a href={item.url} target="_blank" rel="noopener noreferrer">{item.source} ↗</a> : <small>{item.source}</small>}
            {item.turnId && <button className="desk-backlink" type="button" onClick={() => onReturn(item)}>回到这条说明 <ArrowUpRight size={15}/></button>}
          </article>)}
          <small>中文说明由项目整理，未完成医学专业复核，不能据此判断个人病情。</small>
        </>}
    </div>
  );
}
