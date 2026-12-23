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
