import type { HistoryTurn, RetrievalMode, StreamEvent } from "./types.ts";

export const API_BASE =
  process.env.NEXT_PUBLIC_MEDQA_API_URL ?? "http://localhost:8000";

interface ChatPayload {
  question: string;
  mode: RetrievalMode;
  history: HistoryTurn[];
}

export async function streamChat(
  payload: ChatPayload,
  onEvent: (event: StreamEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    throw new Error(`API request failed with status ${response.status}`);
  }
  if (!response.body) {
    throw new Error("Streaming response is unavailable in this browser.");
  }

  const reader = response.body.getReader();
  const idleController = new AbortController();
  // Once fetch has returned a response, aborting the original request signal
  // does not reliably wake a pending ReadableStream reader in every browser.
  // Cancel the reader ourselves and check the signal around each read so the
  // Stop button takes effect even while the server is between SSE events.
  let requestAborted = signal.aborted;
  const onRequestAbort = () => {
    requestAborted = true;
    void reader.cancel().catch(() => undefined);
  };
  signal.addEventListener("abort", onRequestAbort, { once: true });
  const throwIfRequestAborted = () => {
    if (requestAborted || signal.aborted) {
      throw new DOMException("The operation was aborted.", "AbortError");
    }
  };
  let idleTimer: ReturnType<typeof setTimeout>;
  const resetIdle = () => {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(() => {
      idleController.abort();
      void reader.cancel().catch(() => undefined);
    }, 90000);
  };
  resetIdle();
  const decoder = new TextDecoder();
  let buffer = "";
  let terminal = false;

  try {
    while (true) {
      throwIfRequestAborted();
      const { value, done } = await reader.read();
      throwIfRequestAborted();
      if (idleController.signal.aborted)
        throw new Error("回答连接长时间无响应，可以重试。");
      resetIdle();
      buffer += decoder.decode(value, { stream: !done });

      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() ?? "";

      for (const block of blocks) {
        throwIfRequestAborted();
        const data = block
          .split(/\r?\n/)
          .filter((line) => line.startsWith("data:"))
          .map((line) => line.slice(5).trimStart())
          .join("\n");

        if (!data) {
          continue;
        }

        let event: StreamEvent;
        try {
          event = JSON.parse(data) as StreamEvent;
        } catch {
          continue;
        }
        if (event.type === "final" || event.type === "error") terminal = true;
        onEvent(event);
        if (terminal) return;
      }

      if (done) {
        break;
      }
    }
  } finally {
    signal.removeEventListener("abort", onRequestAbort);
    clearTimeout(idleTimer!);
    await reader.cancel().catch(() => undefined);
    reader.releaseLock();
  }
  if (!terminal)
    throw new Error("回答连接中断，尚未收到完整结果。可重试本次问题。");
}
