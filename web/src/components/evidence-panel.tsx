"use client";

import { useId, useState } from "react";
import {
  BookOpen,
  CircleAlert,
  Database,
  FileText,
  Network,
  PhoneCall,
  Quote,
  Wrench,
  X,
} from "lucide-react";

import { EvidenceGraph } from "@/components/evidence-graph";
import {
  citationItems,
  decisionLabel,
  evidenceCounts,
  evidenceDescription,
  evidenceItems,
  evidenceKindLabel,
  extractTriples,
  isEmergencyResponse,
  sourceLabels,
} from "@/lib/format";
import { answerGuidance, citationSummary, evidenceSummary } from "@/lib/answer-trust";
import type { AgentResponse, ToolTrace } from "@/lib/types";
import { claimCoverage } from "@/lib/claim-display";

function GraphFactDetails({properties}: {properties: unknown}) {
  if (!properties || typeof properties !== "object") return null;
  const fact = properties as Record<string, unknown>;
  if (typeof fact.quote !== "string" || typeof fact.fact_id !== "string") return null;
  const text = (key: string) => typeof fact[key] === "string" ? fact[key] : null;
  const url = text("url");
  const location = [text("section"), text("locator")].filter(Boolean).join(" / ");
  return (
    <details className="mt-2 break-words text-xs leading-6">
      <summary>查看图谱事实的原文与条件</summary>
      <blockquote className="mt-2 rounded-lg bg-[var(--surface-muted)] p-3" lang="en">{fact.quote}</blockquote>
      <p>{text("population")} · {text("condition")}</p>
      <p>{text("institution")} · {text("version")}</p>
      <p>{location}</p>
      {url && /^https:\/\//i.test(url) ? (
        <a href={url} target="_blank" rel="noreferrer" className="underline">打开来源网页</a>
      ) : null}
    </details>
  );
}

type EvidenceTab = "evidence" | "graph" | "citations";

interface EvidencePanelProps {
  response?: AgentResponse;
  tools?: ToolTrace[];
  drawer?: boolean;
  onClose?: () => void;
}

function EmptyEvidence() {
  return (
    <div className="flex h-full min-h-80 flex-col items-center justify-center px-6 text-center">
      <div className="flex size-12 items-center justify-center rounded-full border border-[var(--line)] bg-[var(--surface-raised)] text-[var(--primary)]">
        <BookOpen className="size-5" aria-hidden="true" />
      </div>
      <p className="mt-4 text-sm font-semibold text-[var(--ink)]">
        回答后在这里核查依据
      </p>
      <p className="mt-1 max-w-56 text-xs leading-5 text-[var(--ink-soft)]">
        查看本次返回的资料、引用和适用限制，核对具体内容。
      </p>
    </div>
  );
}

export function EvidencePanel({
  response,
  tools = [],
  drawer = false,
  onClose,
}: EvidencePanelProps) {
  const [tab, setTab] = useState<EvidenceTab>("evidence");
  const tabId = useId();
  const counts = evidenceCounts(response?.fused_context);
  const triples = extractTriples(response);
  const items = evidenceItems(response);
  const citations = citationItems(response);
  const sources = sourceLabels(response);
  const guidance = answerGuidance(response);
  const materials = evidenceSummary(response);
  const references = citationSummary(response);
  const decision = response?.reliability_decision;
  const emergency = isEmergencyResponse(response);
  const checked = response ? claimCoverage(response).checked : 0;

  return (
    <div
      role="region"
      aria-label="回答证据"
      className={
        drawer
          ? "fixed inset-y-0 right-0 z-50 flex w-full max-w-md flex-col border-l border-[var(--line)] bg-[var(--surface)] shadow-2xl"
          : "flex h-full min-h-0 flex-col bg-[var(--surface)]"
      }
    >
      <div className="flex h-16 shrink-0 items-center justify-between border-b border-[var(--line)] px-4">
        <div className="flex items-center gap-2.5">
          <span className="flex size-8 items-center justify-center rounded-lg bg-[var(--evidence-soft)] text-[var(--evidence)]">
            <BookOpen className="size-4" aria-hidden="true" />
          </span>
          <div>
            <p className="text-sm font-semibold">证据检查器</p>
            <p className="text-[11px] text-[var(--ink-faint)]">
              资料、适用范围与处理记录
            </p>
          </div>
        </div>
        {drawer ? (
          <button
            type="button"
            onClick={onClose}
            title="关闭证据检查器"
            aria-label="关闭证据检查器"
            className="flex size-10 items-center justify-center rounded-lg text-[var(--ink-soft)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
          >
            <X className="size-5" aria-hidden="true" />
          </button>
        ) : null}
      </div>

      {response?.question ? (
        <div className="shrink-0 border-b border-[var(--line)] px-4 py-3">
          <p className="text-[11px] text-[var(--ink-faint)]">对应问题</p>
          <p aria-label="当前证据对应问题" className="mt-1 break-words text-xs leading-5 text-[var(--ink-soft)]">
            {response.question}
          </p>
        </div>
      ) : null}

      {!response ? (
        <EmptyEvidence />
      ) : emergency ? (
        <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto p-4">
          <section
            aria-label="紧急求助提示"
            className="rounded-xl border border-[var(--danger)] bg-[var(--danger-soft)] p-4 text-[var(--danger)]"
          >
            <div className="flex items-center gap-2">
              <PhoneCall className="size-5 shrink-0" aria-hidden="true" />
              <h2 className="text-base font-semibold">紧急求助</h2>
            </div>
            <p className="mt-3 text-lg font-semibold leading-7">
              请立即拨打 120（中国大陆）
            </p>
            <p className="mt-2 text-sm leading-6">
              不要等待在线回答。请向急救调度员说明情况，并按其指示行动。
            </p>
          </section>
          <p className="mt-4 text-sm leading-6 text-[var(--ink-soft)]">
            {response.llm_generation_count === 0
              ? "本次已直接显示紧急求助提示，无需等待资料检索或模型生成。"
              : "紧急求助优先，请勿等待资料检索或继续在线问答。"}
          </p>
          <p className="mt-2 text-xs text-[var(--ink-faint)]">
            {response.llm_generation_count ?? 0} 次模型生成
          </p>
        </div>
      ) : response.domain === "general" ? (
        <p className="p-4 text-sm text-[var(--ink-soft)]">{materials.detail}</p>
      ) : (
        <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto">
          <div className="border-b border-[var(--line)] p-4">
            <section aria-label="本次资料情况" className="rounded-xl border border-[var(--line)] bg-[var(--surface-muted)] p-3">
              <div className="flex items-center gap-2">
                <BookOpen className="size-4 shrink-0 text-[var(--primary)]" aria-hidden="true" />
                <h2 className="text-sm font-semibold">{materials.title}</h2>
              </div>
              <p className="mt-2 text-xs leading-6 text-[var(--ink-soft)]">{materials.detail}</p>
              {materials.documents + materials.graphItems + materials.otherItems > 0 ? (
                <p aria-label="返回资料条目数" className="mt-2 text-xs leading-6 text-[var(--ink-soft)]">
                  {materials.documents} 段文档原文 · {materials.graphItems} 条图谱记录 · {materials.otherItems} 条其他知识记录
                </p>
              ) : null}
              <p className="mt-2 text-xs leading-6 text-[var(--ink)]">{checked ? "部分关联已有机器核验记录，请在回答下方逐条查看；机器判断可能出错。" : materials.limitation}</p>
            </section>

            <section aria-label="个人适用范围" className="mt-3 rounded-xl border border-[var(--line)] p-3">
              <div className="flex items-start gap-2">
                <CircleAlert className="mt-0.5 size-4 shrink-0 text-[var(--caution)]" aria-hidden="true" />
                <h2 className="text-sm font-semibold">{guidance.title}</h2>
              </div>
              <p className="mt-2 text-xs leading-6 text-[var(--ink-soft)]">{guidance.detail}</p>
              <p className="mt-2 text-xs leading-6">{guidance.nextStep}</p>
            </section>

            <div aria-label="引用情况" className="mt-3 text-xs leading-6 text-[var(--ink-soft)]">
              <p>{references.state === "available" ? "本次列出 " + references.count + " 条引用" : references.state === "empty" ? "本次未列出引用条目" : "本次引用情况未确认"}</p>
              <p>{references.detail}</p>
            </div>

            <details className="mt-3 rounded-lg border border-[var(--line)] px-3 py-2 text-xs leading-6">
              <summary className="font-medium text-[var(--ink-soft)]">查看处理记录</summary>
              <p className="mt-2">{decisionLabel(decision)}</p>
              {decision?.reason_code ? <p className="mt-1 break-words text-[var(--ink-soft)]">处理代码 {decision.reason_code}</p> : null}
              <p className="mt-2 text-[var(--ink-soft)]">
                规则分数用于内部处理，未校准为医学答案的正确概率。来源匹配也不能确认原文支持某项结论。
              </p>
            </details>

            <details className="mt-3"><summary className="text-xs">高级记录与工具轨迹</summary>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {sources.length > 0 ? (
                sources.map((source) => (
                  <span
                    key={source}
                    className="rounded-full border border-[var(--line)] bg-[var(--surface-raised)] px-2 py-1 text-[10px] font-medium text-[var(--ink-soft)]"
                  >
                    {source}
                  </span>
                ))
              ) : (
                <span className="text-[11px] text-[var(--ink-faint)]">
                  暂无结构化来源
                </span>
              )}
            </div>

            {tools.length > 0 ? (
              <div className="mt-3 rounded-lg border border-[var(--line)] bg-[var(--surface-raised)] p-2.5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-1.5 text-[10px] font-semibold text-[var(--ink-soft)]">
                    <Wrench className="size-3 text-[var(--primary)]" aria-hidden="true" />
                    工具调用
                  </div>
                  <span className="text-[10px] text-[var(--ink-faint)]">
                    {tools.length} 步
                  </span>
                </div>
                <div className="mt-2 space-y-1.5">
                  {tools.map((tool, index) => (
                    <div
                      key={`${tool.tool}-${index}`}
                      className="flex items-start gap-2 text-[10px] leading-4"
                    >
                      <span
                        className={`mt-1 size-1.5 shrink-0 rounded-full ${
                          tool.status === "unavailable" ||
                          tool.status === "blocked"
                            ? "bg-[var(--caution)]"
                            : "bg-[var(--evidence)]"
                        }`}
                        aria-hidden="true"
                      />
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center justify-between gap-2">
                          <span className="truncate font-medium text-[var(--ink)]">
                            {tool.label}
                          </span>
                          {typeof tool.elapsed_ms === "number" ? (
                            <span className="shrink-0 text-[var(--ink-faint)]">
                              {Math.round(tool.elapsed_ms)} ms
                            </span>
                          ) : null}
                        </div>
                        <p className="text-[var(--ink-soft)]">{tool.summary}</p>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
            </details>
          </div>

          <div className="sticky top-0 z-10 border-b border-[var(--line)] bg-[var(--surface)] px-3 py-2">
            <div
              className="grid grid-cols-3 gap-1 rounded-lg bg-[var(--surface-muted)] p-1"
              role="tablist"
              aria-label="证据检查器视图"
              onKeyDown={(event) => {
                const keys = ["ArrowLeft", "ArrowRight", "Home", "End"];
                if (!keys.includes(event.key)) return;
                event.preventDefault();
                const tabs: EvidenceTab[] = ["evidence", "graph", "citations"];
                const index = tabs.indexOf(tab);
                const next = event.key === "Home" ? 0 : event.key === "End" ? 2 : (index + (event.key === "ArrowRight" ? 1 : 2)) % 3;
                setTab(tabs[next]);
                event.currentTarget.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
              }}
            >
              <button
                type="button"
                role="tab"
                id={tabId + "-evidence"}
                aria-controls={tabId + "-content"}
                tabIndex={tab === "evidence" ? 0 : -1}
                onClick={() => setTab("evidence")}
                className={`flex min-h-9 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium transition ${
                  tab === "evidence"
                    ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm"
                    : "text-[var(--ink-soft)] hover:text-[var(--ink)]"
                }`}
                aria-selected={tab === "evidence"}
              >
                <FileText className="size-3.5" aria-hidden="true" />
                证据
              </button>
              <button
                type="button"
                role="tab"
                id={tabId + "-graph"}
                aria-controls={tabId + "-content"}
                tabIndex={tab === "graph" ? 0 : -1}
                onClick={() => setTab("graph")}
                className={`flex min-h-9 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium transition ${
                  tab === "graph"
                    ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm"
                    : "text-[var(--ink-soft)] hover:text-[var(--ink)]"
                }`}
                aria-selected={tab === "graph"}
              >
                <Network className="size-3.5" aria-hidden="true" />
                图谱
              </button>
              <button
                type="button"
                role="tab"
                id={tabId + "-citations"}
                aria-controls={tabId + "-content"}
                tabIndex={tab === "citations" ? 0 : -1}
                onClick={() => setTab("citations")}
                className={`flex min-h-9 items-center justify-center gap-1.5 rounded-md px-2 text-xs font-medium transition ${
                  tab === "citations"
                    ? "bg-[var(--surface)] text-[var(--ink)] shadow-sm"
                    : "text-[var(--ink-soft)] hover:text-[var(--ink)]"
                }`}
                aria-selected={tab === "citations"}
              >
                <Quote className="size-3.5" aria-hidden="true" />
                引用
              </button>
            </div>
          </div>

          <div className="p-4" role="tabpanel" id={tabId + "-content"} aria-labelledby={tabId + "-" + tab}>
            {tab === "evidence" ? (
              <div className="space-y-2.5">
                {items.length > 0 ? (
                  items.map((item, index) => (
                    <article
                      key={`${item.kind}-${item.name}-${index}`}
                      className="rounded-xl border border-[var(--line)] bg-[var(--surface-raised)] p-3"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] font-semibold text-[var(--primary)]">
                          {evidenceKindLabel(item.kind)}
                        </span>
                        <span className="text-[10px] text-[var(--ink-faint)]">
                          P{item.priority ?? index + 1}
                        </span>
                      </div>
                      <p className="mt-1.5 text-xs font-medium leading-5 text-[var(--ink)]">
                        {item.name || "结构化知识证据"}
                      </p>
                      <p className="mt-1 line-clamp-3 text-[11px] leading-5 text-[var(--ink-soft)]">
                        {evidenceDescription(item)}
                      </p>
                      {item.sources?.length ? (
                        <p className="mt-2 text-[10px] text-[var(--ink-faint)]">
                          来源：{item.sources.join(" · ")}
                        </p>
                      ) : null}
                      {item.kind === "lightrag_chunk" && typeof item.payload?.content === "string" ? <details className="mt-2 text-xs leading-6"><summary>展开本条文档片段</summary>
                        <p className="mt-2 max-h-96 overflow-y-auto whitespace-pre-wrap break-words rounded-lg bg-[var(--surface-muted)] p-3 text-sm leading-7">{item.payload.content}</p>
                        <p className="mt-2 break-all">来源文件 · {typeof item.payload.file_path === "string" && !["unknown", "unknown_source"].includes(item.payload.file_path) ? item.payload.file_path : "未提供"}</p>
                        <p>机构 · {typeof item.payload.institution === "string" ? item.payload.institution : "未提供"} / 版本 · {typeof item.payload.version === "string" ? item.payload.version : "未提供"}</p>
                        {typeof item.payload.locator === "string" ? <p>原文位置 · {String(item.payload.section ?? "")} / {item.payload.locator}</p> : null}
                        {typeof item.payload.passage === "string" && item.payload.passage !== item.payload.content ? <p className="mt-2" lang="en">{item.payload.passage}</p> : null}
                        {typeof item.payload.url === "string" && /^https:\/\//i.test(item.payload.url) ? (
                          <a href={item.payload.url} target="_blank" rel="noreferrer" className="underline">打开来源网页</a>
                        ) : null}
                        <p>这是本轮返回的文档片段，尚未确认来源权威性、完整上下文和个人适用性。</p>
                      </details> : null}
                      {item.kind === "neo4j_triple" ? <GraphFactDetails properties={item.payload?.properties} /> : null}
                    </article>
                  ))
                ) : (
                  <div className="rounded-xl border border-dashed border-[var(--line-strong)] px-4 py-8 text-center text-xs text-[var(--ink-soft)]">
                    当前回答未产生可展示的结构化证据。
                  </div>
                )}
              </div>
            ) : null}

            {tab === "graph" ? (
              <div className="space-y-3">
                <EvidenceGraph triples={triples} />
                {triples.length > 0 ? (
                  <div className="space-y-2">
                    {triples.slice(0, 5).map((triple, index) => (
                      <div
                        key={`${triple.source}-${triple.target}-${index}`}
                        className="rounded-lg border border-[var(--line)] px-3 py-2 text-[11px] leading-5"
                      >
                        <span className="font-semibold">{triple.source}</span>
                        <span className="mx-1.5 text-[var(--primary)]">
                          → {triple.relation} →
                        </span>
                        <span className="font-semibold">{triple.target}</span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : null}

            {tab === "citations" ? (
              <div className="space-y-2.5">
                <p className="text-xs leading-6 text-[var(--ink-soft)]">{references.detail}</p>
                {citations.length > 0 ? (
                  citations.map((citation, index) => (
                    <article
                      key={`${citation.entity_name}-${index}`}
                      className="rounded-xl border border-[var(--line)] bg-[var(--surface-raised)] p-3"
                    >
                      <div className="flex items-start gap-2">
                        <Quote
                          className="mt-0.5 size-3.5 shrink-0 text-[var(--primary)]"
                          aria-hidden="true"
                        />
                        <div className="min-w-0">
                          <p className="text-xs font-semibold">
                            {citation.entity_name ||
                              citation.raw_text ||
                              "知识引用"}
                          </p>
                          {citation.raw_text &&
                          citation.raw_text !== citation.entity_name ? (
                            <p className="mt-1 line-clamp-2 text-[11px] leading-5 text-[var(--ink-soft)]">
                              {citation.raw_text}
                            </p>
                          ) : null}
                          {citation.source_file ? (
                            <p className="mt-1.5 break-all text-[10px] text-[var(--ink-faint)]">
                              {citation.source_file}
                            </p>
                          ) : null}
                        </div>
                      </div>
                    </article>
                  ))
                ) : (
                  <div className="rounded-xl border border-dashed border-[var(--line-strong)] px-4 py-8 text-center text-xs text-[var(--ink-soft)]">
                    {references.state === "empty"
                      ? "本次未列出引用条目。"
                      : "引用情况尚未确认，请稍后重试或核对相关原文。"}
                  </div>
                )}
              </div>
            ) : null}

            <details className="mt-4 rounded-xl border border-[var(--line)] bg-[var(--surface-muted)] p-3">
              <summary className="text-xs font-semibold">
                <Database className="size-4 text-[var(--primary)]" aria-hidden="true" />
                检索返回条目
              </summary>
              <div className="mt-3 grid grid-cols-3 gap-2 text-center">
                <div>
                  <p className="text-base font-semibold">{counts.vector}</p>
                  <p className="text-[10px] text-[var(--ink-faint)]">向量片段</p>
                </div>
                <div>
                  <p className="text-base font-semibold">{counts.entities}</p>
                  <p className="text-[10px] text-[var(--ink-faint)]">实体与关系</p>
                </div>
                <div>
                  <p className="text-base font-semibold">{counts.graph}</p>
                  <p className="text-[10px] text-[var(--ink-faint)]">图谱命中</p>
                </div>
              </div>
              <p className="mt-3 text-xs leading-6 text-[var(--ink-soft)]">
                上述数量来自检索统计，不能据此判断资料完整、结论正确或是否适用于个人。
              </p>
            </details>
          </div>
        </div>
      )}
    </div>
  );
}
