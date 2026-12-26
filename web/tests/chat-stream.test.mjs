import assert from "node:assert/strict";
import test from "node:test";
import { streamChat } from "../src/lib/api.ts";

const payload = { question: "合成", mode: "mix", history: [] };
async function run(body, handler = () => {}) {
  const old = globalThis.fetch;
  globalThis.fetch = async () =>
    new Response(body, { headers: { "content-type": "text/event-stream" } });
  try {
    return await streamChat(payload, handler, new AbortController().signal);
  } finally {
    globalThis.fetch = old;
  }
}
test("completed final and explicit error are terminal", async () => {
  for (const body of [
    'data: {"type":"final","response":{}}\n\n',
    'data: {"type":"error","message":"synthetic"}\n\n',
  ])
    await run(body);
});
test("closed stream without final is actionable failure", async () => {
  await assert.rejects(
    run('data: {"type":"answer_delta","delta":"partial"}\n\n'),
    /连接中断/,
  );
});
test("bad frame can be skipped but callbacks are not swallowed", async () => {
  await run('data: broken\n\ndata: {"type":"final","response":{}}\n\n');
  await assert.rejects(
    run('data: {"type":"final","response":{}}\n\n', () => {
      throw Error("callback failure");
    }),
    /callback failure/,
  );
});

test("terminal event cancels an open socket and ignores trailing frames", async () => {
  for (const type of ["final", "error"]) {
    let cancelled = false;
    const seen = [];
    const body = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(
          `data: ${JSON.stringify({ type })}\n\ndata: {"type":"answer_delta","delta":"stale"}\n\n`,
        ));
      },
      cancel() { cancelled = true; },
    });
    await run(body, (event) => seen.push(event.type));
    assert.equal(cancelled, true);
    assert.deepEqual(seen, [type]);
  }
});

test("abort after headers cancels a pending reader", async () => {
  const old = globalThis.fetch;
  const controller = new AbortController();
  let cancelled = false;
  globalThis.fetch = async () => new Response(new ReadableStream({
    cancel() {
      cancelled = true;
    },
  }), { headers: { "content-type": "text/event-stream" } });
  try {
    const pending = streamChat(payload, () => {}, controller.signal);
    await Promise.resolve();
    controller.abort();
    await assert.rejects(pending, (error) => error?.name === "AbortError");
    assert.equal(cancelled, true);
  } finally {
    globalThis.fetch = old;
  }
});

test("aborted signal discards a queued terminal frame", async () => {
  const old = globalThis.fetch;
  const controller = new AbortController();
  const encoder = new TextEncoder();
  globalThis.fetch = async () => ({ ok: true, body: new ReadableStream({
    start(stream) {
      stream.enqueue(encoder.encode(
        'data: {"type":"status","stage":"generate","label":"合成"}\n\n' +
        'data: {"type":"final","response":{"answer":"stale"}}\n\n',
      ));
    },
  }) });
  const seen = [];
  try {
    const pending = streamChat(payload, (event) => {
      seen.push(event.type);
      if (event.type === "status") controller.abort();
    }, controller.signal);
    await assert.rejects(pending, (error) => error?.name === "AbortError");
    assert.deepEqual(seen, ["status"]);
  } finally {
    globalThis.fetch = old;
  }
});

test("idle watchdog closes the reader and returns an actionable error", async (t) => {
  t.mock.timers.enable({ apis: ["setTimeout"] });
  let cancelled = false;
  const pending = run(new ReadableStream({ cancel() { cancelled = true; } }));
  const assertion = assert.rejects(pending, /长时间无响应/);
  await Promise.resolve();
  await Promise.resolve();
  t.mock.timers.tick(90001);
  await assertion;
  assert.equal(cancelled, true);
});
