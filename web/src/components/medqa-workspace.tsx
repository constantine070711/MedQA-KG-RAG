"use client";

import {
  Activity,
  Bot,
  Check,
  ChevronRight,
  CircleAlert,
  Copy,
  Database,
  ImagePlus,
  Mic,
  MicOff,
  PanelRightOpen,
  Plus,
  Search,
  Send,
  Settings2,
  Square,
  Stethoscope,
  Trash2,
  UserRound,
  Volume2,
  VolumeX,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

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
  const bottomRef = useRef<HTMLDivElement | null>(null);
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

  function openEvidence(messageId: string) {
    setEvidenceMessageId(messageId);
    if (window.innerWidth < 1280) setDrawerOpen(true);
  }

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
    bottomRef.current?.scrollIntoView({
      behavior: isStreaming ? "auto" : "smooth",
      block: "end",
    });
  }, [messages, stage, isStreaming]);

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
    const question = (questionOverride ?? input).trim();
    if (!question || isStreaming) {
      return;
    }

    const history = retry?.history ?? buildHistory(messages);
    const requestMode = retry?.mode ?? mode;
    speechInput.stop();
    speechOutput.stop();
    const userMessage: ChatMessage = {
      id: createId(),
      role: "user",
      content: question,
    };
    const assistantId = createId();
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

    try {
      await streamChat(
        { question, mode: requestMode, history },
        (event: StreamEvent) => {
          if (abortRef.current !== controller) {
            return;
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
          setInput((current) => current || question);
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
      setInput((current) => current || question);
    } finally {
      if (abortRef.current === controller) {
        abortRef.current = null;
        setIsStreaming(false);
        setStage(null);
        window.setTimeout(() => textareaRef.current?.focus(), 0);
      }
    }
  }

  function stopStreaming() {
    abortRef.current?.abort();
  }

  function resetConversation() {
    abortRef.current?.abort();
    abortRef.current = null;
    speechInput.stop();
    speechOutput.stop();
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
    window.setTimeout(() => textareaRef.current?.focus(), 0);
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
      className="flex h-dvh min-h-0 flex-col overflow-hidden"
    >
      <header className="relative z-20 flex h-16 shrink-0 items-center border-b border-[var(--line)] bg-[color-mix(in_srgb,var(--surface)_94%,transparent)] px-3 backdrop-blur sm:px-4">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-[var(--primary)] text-white shadow-sm">
            <Stethoscope className="size-5" aria-hidden="true" />
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="truncate text-sm font-[750] tracking-normal">
                MedQA
              </p>
              <span className="rounded bg-[var(--primary-soft)] px-1.5 py-0.5 text-[9px] font-bold text-[var(--primary-strong)]">
                开发预览
              </span>
            </div>
            <p className="hidden text-[10px] text-[var(--ink-faint)] sm:block">
              看懂健康知识，查阅回答依据
            </p>
          </div>
        </div>

        <div className="ml-2 flex min-w-0 items-center gap-2 md:ml-4">
          <ApiStatusBadge status={apiStatus} />
        </div>

        <div className="ml-auto flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => setAdvancedOpen(true)}
            aria-label="高级设置"
            className="flex size-11 items-center justify-center rounded-lg text-[var(--ink-soft)] hover:bg-[var(--surface-muted)]"
          >
            <Settings2 className="size-5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={resetConversation}
            title="新建会话"
            aria-label="新建会话"
            className="flex size-10 items-center justify-center rounded-lg text-[var(--ink-soft)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)]"
          >
            <Plus className="size-5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            disabled={!evidenceMessage?.response}
            title="打开证据检查器"
            aria-label="打开证据检查器"
            className="flex size-10 items-center justify-center rounded-lg text-[var(--ink-soft)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)] disabled:opacity-35 xl:hidden"
          >
            <PanelRightOpen className="size-5" aria-hidden="true" />
          </button>
        </div>
      </header>

      <main className="grid min-h-0 flex-1 lg:grid-cols-[236px_minmax(0,1fr)] xl:grid-cols-[236px_minmax(0,1fr)_400px]">
        <aside className="hidden min-h-0 flex-col border-r border-[var(--line)] bg-[color-mix(in_srgb,var(--surface)_78%,transparent)] lg:flex">
          <div className="flex min-h-0 flex-1 flex-col p-3">
            <button
              type="button"
              onClick={resetConversation}
              className="flex min-h-10 w-full items-center justify-center gap-2 rounded-lg bg-[var(--primary)] px-3 text-xs font-semibold text-white transition hover:bg-[var(--primary-strong)]"
            >
              <Plus className="size-4" aria-hidden="true" />
              新建问题
            </button>

            <div className="mt-6 flex items-center justify-between">
              <p className="text-[10px] font-semibold uppercase tracking-normal text-[var(--ink-faint)]">
                问题示例
              </p>
            </div>
            <div className="mt-2 space-y-1.5">
              {EXAMPLES.map((example) => (
                <button
                  key={example.question}
                  type="button"
                  disabled={isStreaming}
                  onClick={() => handleSubmit(example.question)}
                  className="group flex min-h-10 w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs text-[var(--ink-soft)] transition hover:bg-[var(--surface-muted)] hover:text-[var(--ink)] disabled:opacity-45"
                >
                  <Search
                    className="size-3.5 shrink-0 text-[var(--ink-faint)] group-hover:text-[var(--primary)]"
                    aria-hidden="true"
                  />
                  <span className="line-clamp-2 min-w-0 flex-1 text-[11px] leading-4">
                    {example.question}
                  </span>
                  <ChevronRight
                    className="size-3.5 shrink-0 opacity-0 transition group-hover:opacity-100"
                    aria-hidden="true"
                  />
                </button>
              ))}
            </div>

            <div className="mt-auto space-y-2 pt-6">
              {messages.length > 0 ? (
                <button
                  type="button"
                  onClick={resetConversation}
                  className="flex min-h-10 w-full items-center gap-2 rounded-lg px-2.5 text-xs text-[var(--ink-soft)] transition hover:bg-[var(--danger-soft)] hover:text-[var(--danger)]"
                >
                  <Trash2 className="size-4" aria-hidden="true" />
                  清空当前会话
                </button>
              ) : null}
              <div className="rounded-lg border border-[var(--line)] bg-[var(--surface-raised)] px-3 py-2.5">
                <div className="flex items-center justify-between text-[10px] text-[var(--ink-faint)]">
                  <span>当前版本</span>
                  <span className="font-semibold text-[var(--primary)]">
                    v3 开发预览
                  </span>
                </div>
              </div>
            </div>
          </div>
        </aside>

        <section className="flex min-h-0 min-w-0 flex-col">
          <div className="thin-scrollbar min-h-0 flex-1 overflow-y-auto">
            <div className="mx-auto flex min-h-full w-full max-w-3xl flex-col px-4 sm:px-6">
              {messages.length === 0 ? (
                <div className="flex flex-1 flex-col justify-center py-10 sm:py-16">
                  <div className="max-w-2xl">
                    <div className="flex items-center gap-2 text-[var(--primary)]">
                      <span className="flex size-8 items-center justify-center rounded-lg bg-[var(--primary-soft)]">
                        <Activity className="size-4" aria-hidden="true" />
                      </span>
                      <span className="text-xs font-semibold">
                        MedQA 健康知识助手
                      </span>
                    </div>
                    <h1 className="mt-5 max-w-xl text-2xl font-[780] leading-tight tracking-normal text-[var(--ink)] sm:text-3xl">
                      看懂健康知识，查到回答依据
                    </h1>
                    <p className="mt-3 max-w-xl text-sm leading-6 text-[var(--ink-soft)]">
                      了解饮食营养、食品安全、疾病常识和药物用途，也可以问学习与日常操作。健康回答可查看关联原文和适用条件；普通知识回答会说明资料限制。
                    </p>
                    <p className="mt-3 text-sm leading-6 text-[var(--ink-soft)]">
                      用于知识学习，不能诊断病情或决定个人用药。出现急症请立即拨打
                      120（中国大陆）。
                    </p>
                    <div className="mt-4 flex flex-wrap gap-2">
                      <button
                        type="button"
                        onClick={() => {
                          speechOutput.stop();
                          setHealthCheckOpen(true);
                        }}
                        className="min-h-11 rounded-lg border border-[var(--line-strong)] px-3 text-sm text-[var(--primary)]"
                      >
                        核实一段健康说法
                      </button>
                      <button
                        type="button"
                        onClick={() => setImageDialogOpen(true)}
                        className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-[var(--primary)] px-4 text-sm font-semibold text-white hover:bg-[var(--primary-strong)]"
                      >
                        <ImagePlus className="size-4" aria-hidden="true" />
                        从药盒或报告识别文字
                      </button>
                      <button
                        type="button"
                        onClick={() => setCatalogOpen(true)}
                        className="min-h-11 rounded-lg border border-[var(--line-strong)] px-3 text-sm text-[var(--primary)] hover:bg-[var(--primary-soft)]"
                      >
                        查看资料来源与范围
                      </button>
                    </div>
                  </div>

                  <div className="mt-8 grid gap-2 sm:grid-cols-2">
                    {EXAMPLES.map((example) => (
                      <button
                        key={example.question}
                        type="button"
                        onClick={() => handleSubmit(example.question)}
                        disabled={isStreaming}
                        className="group min-h-20 rounded-xl border border-[var(--line)] bg-[var(--surface)] p-4 text-left transition hover:-translate-y-0.5 hover:border-[var(--line-strong)] hover:shadow-sm disabled:opacity-50"
                      >
                        <div className="flex items-center justify-between gap-3">
                          <span className="text-xs font-semibold text-[var(--primary)]">
                            {example.keyPoint.split(" · ")[0]}
                          </span>
                          <ChevronRight
                            className="size-4 text-[var(--ink-faint)] transition group-hover:translate-x-0.5 group-hover:text-[var(--primary)]"
                            aria-hidden="true"
                          />
                        </div>
                        <p className="mt-3 text-sm font-semibold leading-6 text-[var(--ink)]">
                          {example.question}
                        </p>
                        <p className="mt-1 text-[10px] text-[var(--ink-faint)]">
                          {example.keyPoint}
                        </p>
                      </button>
                    ))}
                  </div>
                </div>
              ) : (
                <div
                  className="flex-1 space-y-8 py-6 sm:py-8"
                  aria-live="polite"
                >
                  {messages.map((message) =>
                    message.role === "user" ? (
                      <article
                        key={message.id}
                        className="message-enter flex justify-end gap-3"
                      >
                        <div className="max-w-[86%] rounded-2xl rounded-tr-md bg-[var(--primary)] px-4 py-3 text-sm leading-6 text-white shadow-sm">
                          {message.content}
                        </div>
                        <div className="mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full border border-[var(--line)] bg-[var(--surface)] text-[var(--ink-soft)]">
                          <UserRound className="size-4" aria-hidden="true" />
                        </div>
                      </article>
                    ) : (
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
                        onOpenEvidence={() => openEvidence(message.id)}
                        onRetry={() => {
                          if (message.retry)
                            void handleSubmit(
                              message.retry.question,
                              message.retry,
                            );
                        }}
                        evidenceSelected={evidenceMessage?.id === message.id}
                        speechSupported={speechOutput.supported}
                        speechPlaying={speakingMessageId === message.id}
                        speechVoices={speechOutput.voices}
                        speechVoiceURI={speechOutput.voiceURI}
                        onSpeechVoiceChange={speechOutput.setVoiceURI}
                        onStopSpeech={speechOutput.stop}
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
                    ),
                  )}
                  <div ref={bottomRef} />
                </div>
              )}
            </div>
          </div>

          <div className="shrink-0 border-t border-[var(--line)] bg-[color-mix(in_srgb,var(--surface)_92%,transparent)] px-4 pb-3 pt-3 backdrop-blur sm:px-6">
            <form
              className="mx-auto w-full max-w-3xl"
              onSubmit={(event) => {
                event.preventDefault();
                void handleSubmit();
              }}
            >
              <div className="flex items-end gap-2 rounded-xl border border-[var(--line-strong)] bg-[var(--surface)] p-2 shadow-sm transition focus-within:border-[var(--primary)] focus-within:ring-3 focus-within:ring-[color-mix(in_srgb,var(--primary)_12%,transparent)]">
                <textarea
                  ref={textareaRef}
                  value={input}
                  onChange={(event) => setInput(event.target.value)}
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
                  rows={2}
                  maxLength={2000}
                  placeholder="可以问健康知识或日常问题…"
                  aria-label="输入问题"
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
                  <ImagePlus className="size-4" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={speechInput.toggle}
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
                    disabled={!input.trim()}
                    title="发送问题"
                    aria-label="发送问题"
                    className="flex size-10 shrink-0 items-center justify-center rounded-lg bg-[var(--primary)] text-white transition hover:bg-[var(--primary-strong)] disabled:bg-[var(--line)] disabled:text-[var(--ink-faint)]"
                  >
                    <Send className="size-4" aria-hidden="true" />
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
              <p className="mt-2 text-center text-xs leading-5 text-[var(--ink-soft)]">
                医疗知识辅助，不替代医生诊断或处方。
              </p>
              <PrivacyNotice />
            </form>
          </div>
        </section>

        <aside className="hidden min-h-0 border-l border-[var(--line)] xl:block">
          <EvidencePanel
            key={evidenceMessage?.id ?? "empty"}
            response={evidenceMessage?.response}
            tools={evidenceMessage?.response ? evidenceMessage.tools : []}
          />
        </aside>
      </main>

      {drawerOpen ? (
        <Modal title="回答证据" onClose={() => setDrawerOpen(false)}>
          <EvidencePanel
            key={evidenceMessage?.id ?? "empty"}
            response={evidenceMessage?.response}
            tools={evidenceMessage?.response ? evidenceMessage.tools : []}
          />
        </Modal>
      ) : null}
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
            void handleSubmit(`请介绍${entity}相关的医学知识。`);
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
  evidenceSelected: boolean;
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
  evidenceSelected,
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
  const emergency =
    isEmergencyResponse(message.response) ||
    (message.streaming && stage?.stage === "emergency");
  const guidance = answerGuidance(message.response);

  return (
    <article className="message-enter flex gap-3">
      <div
        className={`mt-0.5 flex size-8 shrink-0 items-center justify-center rounded-full ${
          emergency
            ? "bg-[var(--danger-soft)] text-[var(--danger)]"
            : "bg-[var(--primary-soft)] text-[var(--primary)]"
        }`}
      >
        {emergency ? (
          <CircleAlert className="size-4" aria-hidden="true" />
        ) : (
          <Bot className="size-4" aria-hidden="true" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-center gap-2">
          <p className="text-xs font-semibold text-[var(--ink)]">MedQA</p>
          {message.response || emergency ? (
            <>
              <span
                className={`rounded-full px-2 py-0.5 text-[9px] font-semibold ${
                  emergency ||
                  guidance.kind === "boundary" ||
                  guidance.kind === "error"
                    ? "bg-[var(--danger-soft)] text-[var(--danger)]"
                    : guidance.kind === "general"
                      ? "bg-[var(--surface-muted)] text-[var(--ink-soft)]"
                      : "bg-[var(--caution-soft)] text-[var(--caution)]"
                }`}
              >
                {emergency ? "紧急求助" : guidance.title}
              </span>
              {emergency ? (
                <span className="text-[10px] text-[var(--danger)]">
                  请立即联系急救
                </span>
              ) : null}
            </>
          ) : null}
        </div>

        {message.content ? (
          <>
            {!emergency ? (
              <h2 className="mt-3 text-sm font-semibold">回答要点</h2>
            ) : null}
            <div
              role={emergency ? "alert" : undefined}
              className={`prose-medical mt-2 ${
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
            className="mt-3 rounded-lg border border-[var(--line-strong)] px-3 text-sm text-[var(--primary)]"
          >
            整理就医或药师沟通清单
          </button>
        ) : null}
        {message.response &&
        !message.streaming &&
        !emergency &&
        message.response.domain !== "general" &&
        guidance.kind !== "boundary" &&
        guidance.kind !== "error" &&
        message.response.question ? (
          <TopicReading
            question={message.response.question}
            onSpeak={onSpeakText}
            onStop={onStopSpeech}
            speechSupported={speechSupported}
            speaking={speechPlaying}
          />
        ) : null}
        {checklistOpen ? (
          <ConsultationChecklist
            question={message.response?.question ?? ""}
            onClose={() => setChecklistOpen(false)}
          />
        ) : null}

        {message.response && !message.streaming ? (
          <div className="mt-3 flex flex-wrap items-center gap-2">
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
            {message.response?.domain !== "general" ? <button
              type="button"
              onClick={onOpenEvidence}
              aria-pressed={evidenceSelected}
              className={`flex min-h-8 items-center gap-1 rounded-md px-2 text-[10px] text-[var(--primary)] transition hover:bg-[var(--primary-soft)] ${
                evidenceSelected ? "bg-[var(--primary-soft)]" : ""
              }`}
            >
              <Database className="size-3" aria-hidden="true" />
              查看证据
            </button> : null}
          </div>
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
