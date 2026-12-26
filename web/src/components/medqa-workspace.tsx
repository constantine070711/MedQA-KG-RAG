"use client";

import {
  Check, CircleAlert, Copy, ImagePlus, Mic, MicOff, Plus, Settings2, Square, Trash2, Volume2, VolumeX, ArrowUp, ArrowLeft, ArrowRight, BookOpen, Bookmark, List, SearchCheck, X
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { DeskDialog, DeskIllustration, DeskMark, Notebook, QuestionShelf, type Excerpt } from "./reading-desk";
import { EvidencePanel } from "@/components/evidence-panel";
import { AnswerNotice } from "@/components/answer-notice";
import { ClaimEvidence } from "@/components/claim-evidence";
import { Modal } from "@/components/modal";
import { SourceCatalog } from "@/components/source-catalog";
import { PrivacyNotice } from "@/components/privacy-notice";
import { HealthClaimChecker } from "@/components/health-claim-checker";
import { TopicReading } from "@/components/topic-reading";
import { ConsultationChecklist } from "@/components/consultation-checklist";
import { ImageOcrDialog } from "@/components/image-ocr-dialog";
import { RetrievalModeControl } from "@/components/retrieval-mode-control";
import { WorkflowStatus } from "@/components/workflow-status";
import {
  useSpeechInput,
  useSpeechOutput,
  type SpeechVoiceOption,
} from "@/hooks/use-speech";
import { API_BASE, streamChat } from "@/lib/api";
import { isEmergencyResponse } from "@/lib/format";
import { answerGuidance } from "@/lib/answer-trust";
import type {
  AgentResponse,
  ChatMessage,
  HistoryTurn,
  RetrievalMode,
  StreamEvent,
} from "@/lib/types";

const EXAMPLES = [
  {
    question: "家庭冰箱冷藏和冷冻温度有什么建议？",
    keyPoint: "食品安全 · 看清储存条件",
  },
  {
    question: "盐和钠的质量怎么换算？",
    keyPoint: "饮食营养 · 读懂日常标签",
  },
  {
    question: "如何在手机上设置重复闹钟？",
    keyPoint: "日常辅助 · 解释常见操作",
  },
  {
    question: "高血压和脑卒中有什么关系？",
    keyPoint: "疾病关系 · 了解相关知识",
  },
] as const;

const HOME_PROOF = [
  { index: "01", title: "通俗解释", detail: "先把问题讲明白" },
  { index: "02", title: "原文依据", detail: "再带你查到出处" },
  { index: "03", title: "适用边界", detail: "说明什么情况要谨慎" },
] as const;

function HomeProof() {
  return (
    <section className="desk-proof" aria-label="MedQA 的回答方式">
      <span className="desk-proof-intro">回答会</span>
      <div className="desk-proof-items">
        {HOME_PROOF.map((item) => (
          <div key={item.index}>
            <b>{item.index}</b>
            <strong>{item.title}</strong>
            <span>{item.detail}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

function suggestedFollowUps(response: AgentResponse) {
  if (isEmergencyResponse(response)) return [];
  if (response.domain === "general") {
    return ["能用更简单的话解释吗？", "给我一个具体例子", "还有哪些注意事项？"];
  }
  return ["这个结论适用于什么人群？", "哪些情况需要进一步咨询？", "可以查看对应原文吗？"];
}

type ApiStatus = "checking" | "online" | "offline";

interface StageInfo {
  stage: string;
  label: string;
  detail?: string;
}

function createId() {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return crypto.randomUUID();
  }
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

function buildHistory(messages: ChatMessage[]): HistoryTurn[] {
  const history: HistoryTurn[] = [];
  let lastQuestion = "";

  for (const message of messages) {
    if (message.role === "user") {
      lastQuestion = message.content;
      continue;
    }
    if (!lastQuestion || !message.response?.answer) {
      continue;
    }
    history.push({
      question: lastQuestion,
      answer: message.response.answer,
      safety_level: isEmergencyResponse(message.response)
        ? "emergency"
        : message.response.safety_level,
      is_final_refusal:
        message.response.reliability_decision?.is_final_refusal ?? false,
    });
    lastQuestion = "";
  }

  return history.slice(-6);
}

function ApiStatusBadge({ status }: { status: ApiStatus }) {
  const meta = {
    checking: {
      label: "连接中",
      className: "bg-[var(--surface-muted)] text-[var(--ink-soft)]",
      dot: "bg-[var(--ink-faint)]",
    },
    online: {
      label: "服务就绪",
      className: "bg-[var(--evidence-soft)] text-[var(--evidence)]",
      dot: "bg-[var(--evidence)]",
    },
    offline: {
      label: "服务暂未连接",
      className: "bg-[var(--danger-soft)] text-[var(--danger)]",
      dot: "bg-[var(--danger)]",
    },
  }[status];

  return (
    <span
      className={`hidden items-center gap-1.5 rounded-full px-2.5 py-1 text-[10px] font-medium sm:flex ${meta.className}`}
    >
      <span
        className={`size-1.5 rounded-full ${meta.dot}`}
        aria-hidden="true"
      />
      {meta.label}
    </span>
  );
}

export function MedQAWorkspace() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [stage, setStage] = useState<StageInfo | null>(null);
  const [apiStatus, setApiStatus] = useState<ApiStatus>("checking");
  const [mode, setMode] = useState<RetrievalMode>("mix");
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [evidenceMessageId, setEvidenceMessageId] = useState<string | null>(
    null,
  );
  const [copied, setCopied] = useState(false);
  const [imageDialogOpen, setImageDialogOpen] = useState(false);
  const [advancedOpen, setAdvancedOpen] = useState(false);
  const [healthCheckOpen, setHealthCheckOpen] = useState(false);
  const [imageForCheck, setImageForCheck] = useState(false);
  const [healthDraft, setHealthDraft] = useState<string | null>(null);
  const [readingSize, setReadingSize] = useState("16px");
  const [catalogOpen, setCatalogOpen] = useState(false);
  const [speakingMessageId, setSpeakingMessageId] = useState<string | null>(
    null,
  );
  const abortRef = useRef<AbortController | null>(null);
  // A stop click can finish the request before the browser completes its
  // pointer sequence. Ignore the matching submit caused by that same click.
  const stopGuardRef = useRef<string | null>(null);
  const [fresh, setFresh] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [notesOpen, setNotesOpen] = useState(false);
  const [excerpts, setExcerpts] = useState<Excerpt[]>([]);
  const [focusText, setFocusText] = useState("");
  const contexts = useRef(new Map<string, HistoryTurn[]>());
  const drafts = useRef(new Map<string, { input: string; focus: string }>());
  const composingTurn = useRef("");
  const excerptTarget = useRef<string | null>(null);
  const readingRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const speechInput = useSpeechInput((text) => setInput(text));
  const speechOutput = useSpeechOutput(() => setSpeakingMessageId(null));

  const evidenceMessage = useMemo(() => {
    if (evidenceMessageId !== null) {
      return messages.find((message) => message.id === evidenceMessageId);
    }
    for (let index = messages.length - 1; index >= 0; index -= 1) {
      if (messages[index].role === "assistant" && messages[index].response) {
        return messages[index];
      }
    }
    return undefined;
  }, [messages, evidenceMessageId]);

  const home = fresh || messages.length === 0;
  const turns = messages.filter(m => m.role === "assistant");
  const active = home ? undefined : evidenceMessage;
  const currentResponse = active?.response;
  const hasResources = Boolean(currentResponse && !isEmergencyResponse(currentResponse) &&
    currentResponse.domain !== "general" && currentResponse.safety_level !== "blocked" &&
    currentResponse.reliability_decision?.reason_code !== "SAFETY_BLOCKED");
  const anchor = focusText ? "关于「"+focusText+"」，" : "";
  const draftLimit = Math.max(0, 2000 - anchor.length);
  const activeId = active?.id;
  const complete = Boolean(currentResponse);
  const urgent = isEmergencyResponse(currentResponse) || (active?.streaming && stage?.stage === "emergency");

  function toggleExcerpt(item: Excerpt) {
    setExcerpts(prev => prev.some(entry => entry.key === item.key)
      ? prev.filter(entry => entry.key !== item.key) : [...prev, item]);
  }

  function goToTurn(id: string | null) {
    speechOutput.stop();
    speechInput.stop();
    setSpeakingMessageId(null);
    setHistoryOpen(false);
    setDrawerOpen(false);
    setCopied(false);
    drafts.current.set(activeId ?? "", { input, focus: focusText });
    composingTurn.current = id ?? "";
    const draft = drafts.current.get(composingTurn.current);
    setFocusText(draft?.focus ?? "");
    setInput(draft?.input ?? "");
    setFresh(id === null);
    setEvidenceMessageId(id);
  }

  function openEvidence() {
    if (!window.matchMedia("(min-width: 64rem)").matches) setDrawerOpen(true);
    else {
      const panel = document.querySelector<HTMLElement>(".desk-rail [role=region]");
      panel?.focus({preventScroll:true});
      panel?.querySelector(".desk-resources")?.scrollTo({top:0});
    }
  }

  useEffect(() => {
    readingRef.current?.scrollTo({top: 0, behavior: "instant"});
  }, [activeId, complete, urgent]);

  useEffect(() => {
    if (notesOpen || !excerptTarget.current) return;
    const target = Array.from(
      readingRef.current?.querySelectorAll<HTMLElement>(".desk-turn:not([hidden]) [data-excerpt-key]") ?? []
    ).find(node => node.dataset.excerptKey === excerptTarget.current);
    if (target) {
      target.focus({ preventScroll: true });
      target.scrollIntoView({ block: "center", behavior: "instant" });
    }
    excerptTarget.current = null;
  }, [activeId, notesOpen]);

  useEffect(() => {
    let active = true;
    fetch(`${API_BASE}/api/health`)
      .then((response) => {
        if (!response.ok) {
          throw new Error("health check failed");
        }
        return response.json();
      })
      .then(() => {
        if (active) {
          setApiStatus("online");
        }
      })
      .catch(() => {
        if (active) {
          setApiStatus("offline");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!copied) {
      return;
    }
    const timer = window.setTimeout(() => setCopied(false), 1600);
    return () => window.clearTimeout(timer);
  }, [copied]);

  function updateAssistant(
    assistantId: string,
    updater: (message: ChatMessage) => ChatMessage,
  ) {
    setMessages((current) =>
      current.map((message) =>
        message.id === assistantId ? updater(message) : message,
      ),
    );
  }

  async function handleSubmit(
    questionOverride?: string,
    retry?: ChatMessage["retry"],
  ) {
    const question = (questionOverride ?? (input.trim() ? anchor+input : "")).trim();
    if (!questionOverride && !retry) {
      const stopGuard = stopGuardRef.current;
      if (stopGuard) {
        stopGuardRef.current = null;
        if (stopGuard === question) {
          return;
        }
      }
    } else {
      stopGuardRef.current = null;
    }
    if (!question || isStreaming) {
      return;
    }

    if (question.length > 2000) return;
    // Each response owns the exact six-turn context used for its request.
    const index = active ? messages.indexOf(active) : -1;
    const history = retry?.history ?? (active && index > 0
      ? [...(contexts.current.get(active.id) ?? []), ...buildHistory(messages.slice(index-1, index+1))].slice(-6)
      : []);
    setFresh(false);
    setFocusText("");
    setDrawerOpen(false);
    setCopied(false);
    setSpeakingMessageId(null);
    const requestMode = retry?.mode ?? mode;
    speechInput.stop();
    speechOutput.stop();
    const userMessage: ChatMessage = {
      id: createId(),
      role: "user",
      content: question,
    };
    const assistantId = createId();
    contexts.current.set(assistantId, history);
    drafts.current.delete(activeId ?? "");
    composingTurn.current = assistantId;
    if (window.matchMedia("(pointer: coarse)").matches) textareaRef.current?.blur();
    const assistantMessage: ChatMessage = {
      id: assistantId,
      role: "assistant",
      content: "",
      streaming: true,
      retry: { question, mode: requestMode, history },
    };

    setMessages((current) => [...current, userMessage, assistantMessage]);
    setEvidenceMessageId(assistantId);
    setInput("");
    setIsStreaming(true);
    setStage({
      stage: "queued",
      label: "正在连接问答工作流",
      detail: "准备执行安全检查与证据检索",
    });

    const controller = new AbortController();
    abortRef.current = controller;

    function restoreQuestion() {
      if (composingTurn.current === assistantId) {
        setInput((current) => current || question);
      } else if (!drafts.current.get(assistantId)?.input) {
        drafts.current.set(assistantId, { input: question, focus: "" });
      }
    }

    try {
      await streamChat(
        { question, mode: requestMode, history },
        (event: StreamEvent) => {
          if (abortRef.current !== controller) {
            return;
          }
          if ((event.type === "status" && event.stage === "emergency") ||
              (event.type === "final" && isEmergencyResponse(event.response))) {
            setHistoryOpen(false);
            setNotesOpen(false);
            setAdvancedOpen(false);
            setCatalogOpen(false);
            setDrawerOpen(false);
            setEvidenceMessageId(assistantId);
            speechOutput.stop();
          }
          if (event.type === "status") {
            setStage({
              stage: event.stage,
              label: event.label,
              detail: event.detail,
            });
            setApiStatus("online");
            return;
          }

          if (event.type === "answer_delta") {
            updateAssistant(assistantId, (message) => ({
              ...message,
              content: `${message.content}${event.delta}`,
            }));
            return;
          }

          if (event.type === "tool") {
            updateAssistant(assistantId, (message) => ({
              ...message,
              tools: [
                ...(message.tools ?? []),
                {
                  tool: event.tool,
                  label: event.label,
                  status: event.status,
                  summary: event.summary,
                  elapsed_ms: event.elapsed_ms,
                },
              ],
            }));
            return;
          }

          if (event.type === "final") {
            updateAssistant(assistantId, (message) => ({
              ...message,
              content: event.response.answer ?? message.content,
              response: event.response,
              streaming: false,
              retry: undefined,
            }));
            setStage(null);
            return;
          }

          updateAssistant(assistantId, (message) => ({
            ...message,
            streaming: false,
            error: event.message,
          }));
          setStage(null);
          restoreQuestion();
        },
        controller.signal,
      );
    } catch (error) {
      if (abortRef.current !== controller) {
        return;
      }
      if (error instanceof DOMException && error.name === "AbortError") {
        updateAssistant(assistantId, (message) => ({
          ...message,
          streaming: false,
          content: message.content || "本次生成已停止。",
          error: "本次已停止，尚未获得完整回答。",
        }));
      } else {
        setApiStatus("offline");
        updateAssistant(assistantId, (message) => ({
          ...message,
          streaming: false,
          error:
            "本次请求未完成，可能是网络或服务暂时不可用。可以重试，或稍后再问。",
        }));
      }
      restoreQuestion();
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setIsStreaming(false);
        setStage(null);
        if (composingTurn.current === assistantId && window.matchMedia("(pointer: fine)").matches) {
          textareaRef.current?.focus({ preventScroll: true });
        }
      }
    }
  }

  function stopStreaming(event?: { preventDefault: () => void; stopPropagation: () => void }) {
    event?.preventDefault();
    event?.stopPropagation();
    const pending = [...messages].reverse().find(
      (message) => message.role === "assistant" && message.streaming,
    );
    const question = pending?.retry?.question ?? "";
    if (question) {
      stopGuardRef.current = question;
      window.setTimeout(() => {
        if (stopGuardRef.current === question) stopGuardRef.current = null;
      }, 1000);
    }
    abortRef.current?.abort();
  }

  function resetConversation() {
    abortRef.current?.abort();
    abortRef.current = null;
    stopGuardRef.current = null;
    speechInput.stop();
    speechOutput.stop();
    contexts.current.clear();
    drafts.current.clear();
    composingTurn.current = "";
    excerptTarget.current = null;
    setFresh(false);
    setHistoryOpen(false);
    setNotesOpen(false);
    setFocusText("");
    setExcerpts([]);
    setSpeakingMessageId(null);
    setMessages([]);
    setStage(null);
    setIsStreaming(false);
    setInput("");
    setDrawerOpen(false);
    setEvidenceMessageId(null);
    setImageDialogOpen(false);
    setHealthCheckOpen(false);
    setHealthDraft(null);
    setImageForCheck(false);
    if (window.matchMedia("(pointer: fine)").matches) {
          textareaRef.current?.focus({ preventScroll: true });
        }
  }

  async function copyAnswer(answer?: string) {
    if (!answer) {
      return;
    }
    try {
      await navigator.clipboard.writeText(answer);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div
      style={{ "--reading-font-size": readingSize } as React.CSSProperties}
      className="desk-root flex h-dvh min-h-0 flex-col overflow-hidden"
    >
      <header className="desk-header">
        <div className="desk-header-inner">
          <div className="desk-brand"><DeskMark/>MedQA</div>
          {apiStatus !== "online" && <ApiStatusBadge status={apiStatus}/>}
          <nav aria-label="工作区">
            {turns.length > 0 && <button type="button" aria-label="本次问题" title="本次问题" onClick={() => setHistoryOpen(true)}><List size={18}/><span>本次问题</span><b>{turns.length}</b></button>}
            <button type="button" aria-label="资料目录" title="资料目录" onClick={() => setCatalogOpen(true)}><BookOpen size={18}/><span>资料目录</span></button>
            <button type="button" aria-label="我的摘记" title="我的摘记" onClick={() => setNotesOpen(true)}><Bookmark size={18}/><span>我的摘记</span>{excerpts.length>0 && <b>{excerpts.length}</b>}</button>
            <button type="button" aria-label="高级设置" title="字号与检索模式" onClick={() => setAdvancedOpen(true)}><Settings2 size={18}/></button>
            {!home && <button type="button" aria-label="新建问题" title="新问题，不带入之前的对话" disabled={isStreaming} className="desk-accent" onClick={() => goToTurn(null)}><Plus size={17}/><span>新问题</span></button>}
          </nav>
        </div>
      </header>
      <main className={home ? "desk-home thin-scrollbar" : "desk-reading"+(hasResources ? " with-rail" : "")}>
        <section className="desk-column">
          {home && <div className="desk-welcome">
            <div>
              <h1>今天想<span>弄懂<svg viewBox="0 0 118 14" aria-hidden="true"><path d="M4 10Q57 -1 114 7" stroke="#ff925b" strokeWidth="6" fill="none" strokeLinecap="round"/></svg></span>什么？</h1>
              <p>问问饮食、用药和日常小事。读通俗解释，也能随时查原文。</p>
            </div>
            <DeskIllustration/>
          </div>}
          {home && <HomeProof />}
          <div hidden={home} ref={readingRef} className="desk-page thin-scrollbar">
            {turns.map((message, i) => (
              <div className="desk-turn" key={message.id} hidden={message.id !== activeId}>
                <div className="desk-turn-bar">
                  <button type="button" aria-label="上一问" disabled={i===0} onClick={() => goToTurn(turns[i-1].id)}><ArrowLeft size={17}/></button>
                  <button type="button" onClick={() => setHistoryOpen(true)}>第 {String(i+1).padStart(2,"0")} 问</button>
                  <button type="button" aria-label="下一问" disabled={i===turns.length-1} onClick={() => goToTurn(turns[i+1].id)}><ArrowRight size={17}/></button>
                  {isStreaming && !message.streaming && <button type="button" onClick={() => goToTurn(turns[turns.length-1].id)}>查看正在回答的问题</button>}
                  {hasResources && <button type="button" className="desk-open" onClick={openEvidence}><BookOpen size={17}/>查看本次依据</button>}
                </div>
                {!urgent && <h1>{messages[i*2].content}</h1>}
                <AssistantMessage
                        key={message.id}
                        message={message}
                        stage={stage}
                        isStreaming={isStreaming}
                        onCopy={() =>
                          copyAnswer(
                            message.response?.answer || message.content,
                          )
                        }
                        copied={copied}
                        onOpenEvidence={openEvidence}
                        onRetry={() => {
                          if (message.retry)
                            void handleSubmit(
                              message.retry.question,
                              message.retry,
                            );
                        }}
                        excerpts={excerpts}
                        onExcerpt={item => toggleExcerpt({ ...item, turnId: message.id })}
                        onAsk={(text) => {
                          setFocusText(text);
                          textareaRef.current?.focus({preventScroll:true});
                        }}
                         onFollowUp={(text) => {
                           stopGuardRef.current = null;
                           setFocusText("");
                           setInput(text);
                           window.setTimeout(() => textareaRef.current?.focus({preventScroll:true}), 0);
                         }}
                        speechSupported={speechOutput.supported}
                        speechPlaying={speakingMessageId === message.id}
                        speechVoices={speechOutput.voices}
                        speechVoiceURI={speechOutput.voiceURI}
                        onSpeechVoiceChange={speechOutput.setVoiceURI}
                        onStopSpeech={() => { speechOutput.stop(); setSpeakingMessageId(null); }}
                        onSpeakText={(text) => {
                          speechOutput.speak(text);
                          setSpeakingMessageId(message.id);
                        }}
                        onToggleSpeech={() => {
                          const answer =
                            message.response?.answer || message.content;
                          if (speakingMessageId === message.id) {
                            speechOutput.stop();
                            setSpeakingMessageId(null);
                          } else if (answer) {
                            speechOutput.speak(answer);
                            setSpeakingMessageId(message.id);
                          }
                        }}
                      />
              </div>
            ))}
          </div>
          <div className="desk-dock">
            <form
              className="desk-composer"
              onSubmit={(event) => {
                event.preventDefault();
                void handleSubmit();
              }}
            >
              {focusText && <div className="desk-anchor"><span title={focusText}>追问 · {focusText}</span><button type="button" aria-label="取消引用" onClick={() => setFocusText("")}><X size={16}/></button></div>}
              {input.length > draftLimit && <p role="alert">引用和问题共超过 2000 字，请缩短问题或取消引用。</p>}
              <div className="desk-input">
                <textarea
                  ref={textareaRef}
                  value={input}
                  onChange={(event) => {
                    stopGuardRef.current = null;
                    setInput(event.target.value);
                  }}
                  onKeyDown={(event) => {
                    if (
                      event.key === "Enter" &&
                      !event.shiftKey &&
                      !event.nativeEvent.isComposing
                    ) {
                      event.preventDefault();
                      void handleSubmit();
                    }
                  }}
                  rows={1}
                  maxLength={draftLimit}
                  placeholder={home ? "写下你的问题，或粘贴一段想看懂的文字…" : focusText ? "想进一步了解这句话的哪一点？" : "继续追问当前问题…"}
                  aria-label="健康知识问题"
                  className="thin-scrollbar max-h-36 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-sm leading-6 text-[var(--ink)] outline-none placeholder:text-[var(--ink-faint)]"
                />
                <button
                  type="button"
                  onClick={() => setImageDialogOpen(true)}
                  disabled={isStreaming}
                  title="识别药盒或化验单图片"
                  aria-label="识别药盒或化验单图片"
                  className="flex size-10 shrink-0 items-center justify-center rounded-lg text-[var(--ink-soft)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)] disabled:opacity-35"
                >
                  <ImagePlus size={18} aria-hidden="true" /><span>识别图片</span>
                </button>
                <button type="button" className="desk-check" disabled={isStreaming}
                  onClick={() => { speechOutput.stop(); setHealthDraft(input.trim() || null); setHealthCheckOpen(true); }}
                  aria-label="核实一段健康说法" title="核实一段健康说法">
                  <SearchCheck size={18}/><span>核实说法</span>
                </button>
                <button type="button" onClick={speechInput.toggle}
                  disabled={!speechInput.supported || isStreaming}
                  title={
                    speechInput.supported
                      ? speechInput.listening
                        ? "停止语音输入"
                        : "语音输入"
                      : "当前浏览器不支持语音输入"
                  }
                  aria-label={
                    speechInput.listening ? "停止语音输入" : "语音输入"
                  }
                  aria-pressed={speechInput.listening}
                  className={`flex size-10 shrink-0 items-center justify-center rounded-lg transition disabled:opacity-35 ${
                    speechInput.listening
                      ? "bg-[var(--danger-soft)] text-[var(--danger)]"
                      : "text-[var(--ink-soft)] hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
                  }`}
                >
                  {speechInput.listening ? (
                    <MicOff className="size-4" aria-hidden="true" />
                  ) : (
                    <Mic className="size-4" aria-hidden="true" />
                  )}
                </button>
                {isStreaming ? (
                  <button
                    type="button"
                    onClick={stopStreaming}
                    title="停止生成"
                    aria-label="停止生成"
                    className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-[var(--surface-muted)] text-[var(--ink)] transition hover:bg-[var(--line)]"
                  >
                    <Square
                      className="size-4 fill-current"
                      aria-hidden="true"
                    />
                  </button>
                ) : (
                  <button
                    type="submit"
                    disabled={!input.trim() || input.length > draftLimit}
                    title="发送问题"
                    aria-label="发送问题"
                    className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-[var(--primary)] text-white transition hover:bg-[var(--primary-strong)] disabled:bg-[var(--line)] disabled:text-[var(--ink-faint)]"
                  >
                    <ArrowUp size={21} aria-hidden="true"/>
                  </button>
                )}
              </div>
              {speechOutput.error ? (
                <p role="status" className="mt-2 text-sm text-[var(--danger)]">
                  {speechOutput.error}
                </p>
              ) : null}
              {speechInput.error ? (
                <p
                  role="alert"
                  className="mt-2 text-center text-[10px] text-[var(--danger)]"
                >
                  {speechInput.error}
                </p>
              ) : null}
              <div className="desk-privacy">
                <PrivacyNotice className="shrink-0" />
                <p className="min-w-0 flex-1 text-center text-[11px] leading-5 text-[var(--ink-faint)]">
                  医疗知识辅助，不替代医生诊断或处方。
                </p>
              </div>
            </form>
          </div>
          {home && <QuestionShelf examples={EXAMPLES} disabled={isStreaming || Boolean(input.trim())} onAsk={q => void handleSubmit(q)}/>}
        </section>
        {hasResources && <aside className="desk-rail">
          <EvidencePanel key={activeId} response={currentResponse} tools={active?.tools}/>
        </aside>}
      </main>
      {drawerOpen && hasResources && <DeskDialog title="本题资料" sheet onClose={() => setDrawerOpen(false)}>
        <EvidencePanel key={activeId} response={currentResponse} tools={active?.tools} drawer onClose={() => setDrawerOpen(false)}/>
      </DeskDialog>}
      {notesOpen && <DeskDialog title="我的摘记" onClose={() => setNotesOpen(false)}>
        <Notebook items={excerpts} onRemove={toggleExcerpt} onReturn={item => {
          if (!item.turnId) return;
          excerptTarget.current = item.key;
          setNotesOpen(false);
          goToTurn(item.turnId);
        }}/>
      </DeskDialog>}
      {historyOpen && <DeskDialog title="本次问题" onClose={() => setHistoryOpen(false)}>
        <div className="desk-history">
          <p>选中任意一问，接着它的上下文追问。刷新页面后记录消失。</p>
          {turns.map((turn,i) => <button key={turn.id} type="button" aria-current={activeId===turn.id ? "page" : undefined} onClick={() => goToTurn(turn.id)}>
            <b>{String(i+1).padStart(2,"0")}</b><span>{messages[i*2].content}</span>
            {turn.streaming ? "回答中" : turn.error ? "未完成" : <ArrowRight size={16}/>}
          </button>)}
          <details><summary>清空当前会话</summary>
            <p>这会同时清空所有问题、草稿和摘记。</p>
            <button type="button" onClick={resetConversation}><Trash2 size={16}/>确认清空</button>
          </details>
        </div>
      </DeskDialog>}

      {healthCheckOpen ? (
        <HealthClaimChecker
          initialText={healthDraft ?? input}
          onClose={() => {
            setHealthCheckOpen(false);
            setHealthDraft(null);
          }}
          onImage={(draft) => {
            setHealthDraft(draft);
            setImageForCheck(true);
            setHealthCheckOpen(false);
            setImageDialogOpen(true);
          }}
        />
      ) : null}
      {advancedOpen ? (
        <Modal title="高级设置" onClose={() => setAdvancedOpen(false)}>
          <label className="mb-4 block">
            阅读字号
            <select
              aria-label="阅读字号"
              value={readingSize}
              onChange={(e) => setReadingSize(e.target.value)}
              className="ml-3 min-h-11 rounded-lg border px-3"
            >
              <option value="16px">标准</option>
              <option value="20px">大字</option>
              <option value="24px">特大字</option>
            </select>
          </label>
          <button
            type="button"
            onClick={() => {
              speechOutput.stop();
              setAdvancedOpen(false);
              setHealthCheckOpen(true);
            }}
            className="mb-4 min-h-11 rounded-lg border px-3"
          >
            核实一段健康说法
          </button>
          <p className="mb-4 text-sm">
            默认使用综合检索。以下设置适合需要对照检索方式的用户，普通提问可保持默认。
          </p>
          <RetrievalModeControl
            value={mode}
            onChange={setMode}
            disabled={isStreaming}
          />
          <button
            type="button"
            className="mt-6 min-h-11 text-sm text-[var(--primary)] underline"
            onClick={() => {
              setAdvancedOpen(false);
              setCatalogOpen(true);
            }}
          >
            查看资料来源清单
          </button>
        </Modal>
      ) : null}
      {catalogOpen ? (
        <SourceCatalog onClose={() => setCatalogOpen(false)} />
      ) : null}

      {imageDialogOpen ? (
        <ImageOcrDialog
          onClose={() => {
            setImageDialogOpen(false);
            if (imageForCheck) setHealthCheckOpen(true);
            setImageForCheck(false);
          }}
          onUseText={(text) => {
            if (imageForCheck) {
              setHealthDraft(text);
              setImageForCheck(false);
              setHealthCheckOpen(true);
              return;
            }
            setInput(text);
            window.setTimeout(() => textareaRef.current?.focus(), 0);
          }}
          onAskEntity={(entity) => {
            void handleSubmit(
              `请介绍药品「${entity}」的基础资料、用途、常见不良反应和外包装信息。`,
            );
          }}
        />
      ) : null}
    </div>
  );
}

interface AssistantMessageProps {
  message: ChatMessage;
  stage: StageInfo | null;
  isStreaming: boolean;
  copied: boolean;
  onCopy: () => void;
  onOpenEvidence: () => void;
  onRetry: () => void;
  excerpts: Excerpt[];
  onExcerpt: (item: Excerpt) => void;
  onAsk: (text: string) => void;
  onFollowUp: (text: string) => void;
  speechSupported: boolean;
  speechPlaying: boolean;
  speechVoices: SpeechVoiceOption[];
  speechVoiceURI: string;
  onSpeechVoiceChange: (voiceURI: string) => void;
  onToggleSpeech: () => void;
  onSpeakText: (text: string) => void;
  onStopSpeech: () => void;
}

function AssistantMessage({
  message,
  stage,
  isStreaming,
  copied,
  onCopy,
  onOpenEvidence,
  onRetry,
  excerpts, onExcerpt, onAsk, onFollowUp,
  speechSupported,
  speechPlaying,
  speechVoices,
  speechVoiceURI,
  onSpeechVoiceChange,
  onToggleSpeech,
  onSpeakText,
  onStopSpeech,
}: AssistantMessageProps) {
  const [checklistOpen, setChecklistOpen] = useState(false);
  const [feedback, setFeedback] = useState<"helpful" | "improve" | null>(null);
  const emergency =
    isEmergencyResponse(message.response) ||
    (message.streaming && stage?.stage === "emergency");
  const guidance = answerGuidance(message.response);

  return (
    <article data-message-id={message.id} className="message-enter desk-answer">
      <div className="min-w-0">
        {emergency && message.content ? <h2 className="desk-urgent">紧急求助</h2> :
          message.response && <div className={"desk-guidance "+guidance.kind}>
            <strong>{guidance.title}</strong>
            {guidance.kind !== "general" && <p>{guidance.detail}</p>}
          </div>}
        {message.response && !message.streaming && !emergency && message.response.domain !== "general" && guidance.kind !== "boundary" && guidance.kind !== "error" && !message.response.reliability_decision?.is_final_refusal && message.response.question ? (
          <TopicReading
            busy={isStreaming}
            excerpts={excerpts}
            onExcerpt={onExcerpt}
            onAsk={onAsk}
            question={message.response.question}
            onSpeak={onSpeakText}
            onStop={onStopSpeech}
            speechSupported={speechSupported}
            speaking={speechPlaying}
          />
        ) : null}

        {message.content ? (
          <>
            {!emergency ? (
              <h2 className="desk-ai-heading">AI 回答</h2>
            ) : null}
            <div
              role={emergency ? "alert" : undefined}
              className={`prose-medical mt-5 ${
                emergency
                  ? "rounded-xl border border-[var(--danger)] bg-[var(--danger-soft)] p-3 text-[var(--danger)] "
                  : ""
              }${message.streaming ? "stream-caret" : ""}`}
            >
              <ReactMarkdown remarkPlugins={[remarkGfm]}>
                {message.content}
              </ReactMarkdown>
            </div>
          </>
        ) : emergency ? (
          <p
            role="alert"
            className="mt-3 rounded-xl bg-[var(--danger-soft)] p-3 text-sm font-semibold leading-6 text-[var(--danger)]"
          >
            请立即拨打 120（中国大陆），不要等待在线回答。
          </p>
        ) : message.streaming && stage ? (
          <WorkflowStatus
            stage={stage.stage}
            label={stage.label}
            detail={stage.detail}
          />
        ) : null}

        {message.error ? (
          <div
            role="alert"
            className="mt-3 flex items-start gap-2 rounded-lg bg-[var(--danger-soft)] px-3 py-2 text-xs leading-5 text-[var(--danger)]"
          >
            <CircleAlert
              className="mt-0.5 size-4 shrink-0"
              aria-hidden="true"
            />
            <div>
              <p>{message.error}</p>
              {message.retry ? (
                <button
                  type="button"
                  disabled={isStreaming}
                  onClick={onRetry}
                  className="mt-2 rounded-lg border border-current px-3 text-sm disabled:opacity-40"
                >
                  重试本次问题
                </button>
              ) : null}
            </div>
          </div>
        ) : null}

        {message.response && !message.streaming ? (
          <AnswerNotice response={message.response} />
        ) : null}
        {message.response && !message.streaming && !emergency && message.response.domain !== "general" ? (
          <ClaimEvidence response={message.response} />
        ) : null}
        {message.response && !message.streaming && !emergency && message.response.domain !== "general" ? (
          <button
            type="button"
            onClick={() => setChecklistOpen(true)}
            className="desk-consult"
          >
            整理就医或药师沟通清单
          </button>
        ) : null}
        {checklistOpen ? (
          <ConsultationChecklist
            question={message.response?.question ?? ""}
            onClose={() => setChecklistOpen(false)}
          />
        ) : null}

        {message.response && !message.streaming ? (
          <div className="desk-answer-tools mt-4 flex flex-wrap items-center gap-2 border-t border-[var(--line)] pt-3">
            {!emergency && message.response.domain !== "general" && message.response.safety_level !== "blocked" && message.response.reliability_decision?.reason_code !== "SAFETY_BLOCKED" && (
              <button type="button" onClick={onOpenEvidence}><BookOpen size={16}/>查阅资料</button>
            )}
            {speechSupported && speechVoices.length > 0 ? (
              <label
                className="flex min-h-8 max-w-56 items-center gap-1 rounded-md border border-[var(--line)] bg-[var(--surface)] px-2 text-[10px] text-[var(--ink-faint)]"
                title="选择朗读声音，列表来自当前浏览器可用的中文语音"
              >
                <Settings2 className="size-3 shrink-0" aria-hidden="true" />
                <span className="sr-only">选择朗读声音</span>
                <select
                  value={speechVoiceURI}
                  onChange={(event) => onSpeechVoiceChange(event.target.value)}
                  aria-label="选择朗读声音"
                  className="min-w-0 max-w-48 bg-transparent text-[10px] text-[var(--ink-soft)] outline-none"
                >
                  <option value="">自动选择（推荐）</option>
                  {speechVoices.map((voice) => (
                    <option key={voice.voiceURI} value={voice.voiceURI}>
                      {voice.name}
                      {voice.localService ? "" : " · 在线"}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            <button
              type="button"
              onClick={onToggleSpeech}
              disabled={!speechSupported}
              title={
                speechSupported
                  ? speechPlaying
                    ? "停止朗读"
                    : "朗读回答"
                  : "当前浏览器不支持语音朗读"
              }
              aria-label={speechPlaying ? "停止朗读" : "朗读回答"}
              aria-pressed={speechPlaying}
              className="flex min-h-8 items-center gap-1 rounded-md px-2 text-[10px] text-[var(--ink-faint)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)] disabled:opacity-35"
            >
              {speechPlaying ? (
                <VolumeX className="size-3" aria-hidden="true" />
              ) : (
                <Volume2 className="size-3" aria-hidden="true" />
              )}
              {speechPlaying ? "停止" : "朗读"}
            </button>
            <button
              type="button"
              onClick={onCopy}
              title="复制回答"
              aria-label="复制回答"
              className="flex min-h-8 items-center gap-1 rounded-md px-2 text-[10px] text-[var(--ink-faint)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
            >
              {copied ? (
                <Check className="size-3" aria-hidden="true" />
              ) : (
                <Copy className="size-3" aria-hidden="true" />
              )}
              {copied ? "已复制" : "复制"}
            </button>
          </div>
        ) : null}

        {message.response && !message.streaming && !emergency ? (
          <>
            {suggestedFollowUps(message.response).length > 0 ? (
              <section className="desk-next" aria-label="推荐继续追问">
                <span>接着问</span>
                <div>
                  {suggestedFollowUps(message.response).map((question) => (
                    <button key={question} type="button" onClick={() => onFollowUp(question)}>
                      {question}
                    </button>
                  ))}
                </div>
              </section>
            ) : null}
            <div className="desk-feedback" aria-label="回答反馈">
              <span>这条回答对你有帮助吗？</span>
              <button type="button" aria-pressed={feedback === "helpful"} onClick={() => setFeedback("helpful")}>有帮助</button>
              <button type="button" aria-pressed={feedback === "improve"} onClick={() => setFeedback("improve")}>还需要解释</button>
              {feedback ? <small role="status">已记录在本页</small> : null}
            </div>
          </>
        ) : null}

        {isStreaming &&
        message.streaming &&
        message.content &&
        stage &&
        !emergency ? (
          <p className="mt-3 flex items-center gap-1.5 text-[10px] text-[var(--ink-faint)]">
            <span className="size-1.5 rounded-full bg-[var(--primary)] status-pulse" />
            {stage.label}
          </p>
        ) : null}
      </div>
    </article>
  );
}
