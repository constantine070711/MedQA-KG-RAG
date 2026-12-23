#!/usr/bin/env node
"use strict";

/**
 * Browser smoke checks against a running local MedQA production server.
 *
 * Usage
 *   node scripts/test_web_smoke.cjs --base-url http://127.0.0.1:3000
 *
 * Install Playwright separately or expose it with NODE_PATH. All API responses
 * are synthetic fixtures. External requests are blocked. No model, real OCR,
 * microphone, screenshots, or saved user data are used by these checks.
 */

const assert = require("node:assert/strict");

function readBaseUrl() {
  const args = process.argv.slice(2);
  if (args.length !== 0 && (args.length !== 2 || args[0] !== "--base-url")) {
    throw new Error("Expected --base-url followed by a local HTTP URL.");
  }
  const index = args.indexOf("--base-url");
  const value = index >= 0
    ? args[index + 1]
    : process.env.MEDQA_SMOKE_BASE_URL || "http://127.0.0.1:3000";
  const url = new URL(value);
  if (!(["http:", "https:"].includes(url.protocol) &&
      ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname))) {
    throw new Error("Smoke checks require a localhost HTTP server.");
  }
  if (url.username || url.password || url.search || url.hash || url.pathname !== "/") {
    throw new Error("Use a local origin without credentials, query, or path.");
  }
  return url;
}

const ANSWER = "合成页面验证回答，仅用于界面回归。\n\n- 合成要点甲\n- 合成要点乙";
const EDITED_OCR = "合成识别文字，仅用于页面校对流程";
const QUESTION = "合成后续问题，仅用于页面回归";
const EMERGENCY_QUESTION = "合成急症页面场景";
const LEGACY_EMERGENCY_QUESTION = "合成旧版急症页面场景";
const EMERGENCY_ANSWER = "请立即拨打 **120**（中国大陆）。\n\n不要等待在线回答，请按急救调度员指示行动。";
const ROUND_ONE = "证据回归第一轮";
const ROUND_TWO = "证据回归第二轮";
const ROUND_PENDING = "证据回归等待轮";
const ROUND_EMPTY = "证据回归无资料轮";
const ROUND_FAILURE = "证据回归失败轮";

function syntheticResponse(question, mode = "mix") {
  const response = {
    question,
    retrieval_mode: mode,
    answer: ANSWER,
    safety_level: "safe",
    mentions: ["合成实体甲"],
    llm_generation_count: 1,
    reliability_decision: {
      decision: "allow",
      is_final_refusal: false,
      reason: "合成验证数据，不代表医学判断",
    },
    citations: {
      citation_present: true,
      reference_items: [{
        entity_name: "合成引用条目",
        raw_text: "合成资料文字，仅用于界面回归",
        source_file: "synthetic-ui-smoke.md",
      }],
      grounded_ratio: 1,
      total_references: 1,
    },
    fused_context: {
      evidence_sources: { lightrag_vector: 1, neo4j_graph: 1 },
      evidence: [
        {
          kind: "lightrag_chunk",
          name: "合成文档证据",
          payload: {content: "合成原文内容，仅用于界面回归"},
          sources: ["synthetic-ui-smoke.md"],
        },
        {
          kind: "neo4j_triple",
          name: "合成图谱关系",
          payload: {
            source: "合成实体甲",
            relation_type: "RELATED_TO",
            target: "合成实体乙",
          },
          sources: ["synthetic-ui-smoke.md"],
        },
      ],
    },
    errors: [],
  };
  if (question.startsWith("证据回归")) {
    response.answer = "合成证据回答 " + question;
    response.fused_context.evidence[0].name = question + "文档";
    response.fused_context.evidence[0].payload.content = question + "原文";
    response.fused_context.evidence[1].payload.source = question + "实体甲";
    response.fused_context.evidence[1].payload.target = question + "实体乙";
    response.citations.reference_items[0].source_file = question + ".md";
    if (question === ROUND_EMPTY) {
      response.citations = {};
      response.fused_context = {};
    }
  }
  return response;
}

function streamBody(question, mode = "mix") {
  if ([EMERGENCY_QUESTION, LEGACY_EMERGENCY_QUESTION].includes(question)) {
    const legacy = question === LEGACY_EMERGENCY_QUESTION;
    const response = {
      question,
      answer: EMERGENCY_ANSWER,
      safety_level: legacy ? "safe" : "emergency",
      llm_generation_count: 0,
      reliability_decision: {
        decision: "revise",
        reason_code: "EMERGENCY_ESCALATION",
        confidence: legacy ? 0.98 : null,
        reliability_score: null,
        is_final_refusal: false,
      },
      citations: {},
      fused_context: {},
      errors: [],
    };
    const emergencyEvents = [
      {type: "status", stage: "emergency", label: "请立即联系急救"},
      {
        type: "tool", tool: "safety.emergency", label: "紧急求助分流",
        status: "completed", summary: "已直接显示求助提示", elapsed_ms: 0,
      },
      {type: "answer_delta", delta: EMERGENCY_ANSWER},
      {type: "final", request_id: "synthetic-emergency", elapsed_ms: 0, response},
    ];
    return emergencyEvents.map((event) => "data: " + JSON.stringify(event) + "\n\n").join("");
  }
  const response = syntheticResponse(question, mode);
  const events = [
    {type: "status", stage: "generate", label: "合成工作流处理中"},
    {
      type: "tool",
      tool: "synthetic.retrieve",
      label: question.startsWith("证据回归") ? question + "工具" : "合成检索工具",
      status: "completed",
      summary: "合成文档 1 条",
      elapsed_ms: 1,
    },
    {type: "answer_delta", delta: response.answer},
    {
      type: "final",
      request_id: "synthetic-ui-smoke",
      elapsed_ms: 1,
      response,
    },
  ];
  return events.map((event) => "data: " + JSON.stringify(event) + "\n\n").join("");
}

async function main() {
  const base = readBaseUrl();
  let playwright;
  try {
    playwright = require("playwright");
  } catch (error) {
    throw new Error("Playwright is required. Expose an installed package with NODE_PATH.", {cause: error});
  }
  const browser = await playwright.chromium.launch({
    headless: true,
    ...(process.env.MEDQA_SMOKE_BROWSER_CHANNEL
      ? {channel: process.env.MEDQA_SMOKE_BROWSER_CHANNEL}
      : {}),
  });
  let checks = 0;
  const pass = (name) => {
    checks += 1;
    console.log("PASS " + name);
  };
  try {
    for (const viewport of [
      {width: 1440, height: 1000},
      {width: 390, height: 844},
      {width: 320, height: 740},
    ]) {
      const context = await browser.newContext({viewport, serviceWorkers: "block"});
      const page = await context.newPage();
      page.setDefaultTimeout(10000);
      const errors = [];
      const calls = [];
      const unexpectedApi = [];
      let failNextChat = false;
      let releasePending;
      let pendingReceived;
      page.on("pageerror", (error) => errors.push(error.message));
      await context.route("**/*", async (route) => {
        const request = route.request();
        const url = new URL(request.url());
        const headers = {
          "access-control-allow-origin": base.origin,
          "access-control-allow-methods": "GET, POST, OPTIONS",
          "access-control-allow-headers": "content-type,accept",
        };
        if (url.pathname.startsWith("/api/")) {
          if (request.method() === "OPTIONS") {
            await route.fulfill({status: 204, headers});
            return;
          }
          if (url.pathname === "/api/health") {
            await route.fulfill({status: 200, headers, json: {status: "synthetic-smoke"}});
            return;
          }
          if (url.pathname === "/api/tools/execute") {
            const body = request.postDataJSON();
            assert.equal(body.tool, "list_supported_entities");
            await route.fulfill({
              status: 200, headers,
              json: {data: {entities: [{name: "合成实体甲", entity_type: "concept"}]}},
            });
            return;
          }
          if (url.pathname === "/api/chat/stream") {
            const body = request.postDataJSON();
            calls.push(body);
            if (body.question === ROUND_PENDING) {
              await new Promise((resolve) => {
                releasePending = resolve;
                pendingReceived?.();
              });
            }
            if (failNextChat || body.question === ROUND_FAILURE) {
              failNextChat = false;
              await route.fulfill({status: 503, headers, json: {detail: "synthetic failure"}});
            } else {
              await route.fulfill({
                status: 200,
                headers: {...headers, "content-type": "text/event-stream; charset=utf-8"},
                body: streamBody(body.question, body.mode),
              });
            }
            return;
          }
          unexpectedApi.push(url.pathname);
          await route.abort("blockedbyclient");
          return;
        }
        if (url.origin === base.origin) {
          await route.continue();
        } else {
          await route.abort("blockedbyclient");
        }
      });
      try {
        await page.goto(base.href, {waitUntil: "networkidle"});
        await page.getByRole("heading", {name: "输入一个医疗知识问题", exact: true}).waitFor();
        await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).waitFor();
        if (viewport.width >= 640) {
          await page.getByText("服务就绪", {exact: true}).waitFor();
        }
        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
        pass(viewport.width + "px homepage and horizontal layout");

        await page.locator("main > section").getByRole("button", {
          name: /2型糖尿病有哪些常见症状/,
        }).click();
        await page.getByText("合成页面验证回答，仅用于界面回归。", {exact: true}).waitFor();
        await page.getByText("合成要点甲", {exact: true}).waitFor();
        assert.equal(calls[0].question, "2型糖尿病有哪些常见症状？");
        assert.equal(calls[0].mode, "mix");
        assert.deepEqual(calls[0].history, []);
        pass(viewport.width + "px example question and synthetic SSE answer");

        if (viewport.width < 1280) {
          await page.getByRole("button", {name: "打开证据检查器", exact: true}).click();
        }
        const visibleTab = (name) => page.getByRole("tab", {name, exact: true});
        await page.getByText("合成文档证据", {exact: true}).filter({visible: true}).waitFor();
        await page.getByText("合成检索工具", {exact: true}).filter({visible: true}).waitFor();
        await visibleTab("图谱").click();
        await page.getByRole("img", {name: "Neo4j 知识图谱证据关系图", exact: true}).waitFor();
        await visibleTab("引用").click();
        await page.getByText("synthetic-ui-smoke.md", {exact: true}).filter({visible: true}).waitFor();
        if (viewport.width < 1280) {
          await page.getByRole("button", {name: "关闭证据检查器", exact: true}).last().click();
        }
        pass(viewport.width + "px evidence, graph, citations, and tool trace");

        await page.getByRole("button", {name: "识别药盒或化验单图片", exact: true}).click();
        const dialog = page.getByRole("dialog", {name: "药盒 / 报告文字识别", exact: true});
        await dialog.waitFor();
        await dialog.getByRole("radio", {name: "本地识别", exact: true}).click();
        await dialog.getByText("本地识别不会上传图片，适合清晰截图", {exact: true}).waitFor();
        await dialog.getByRole("textbox", {name: "识别文字", exact: true}).fill(EDITED_OCR);
        await dialog.getByRole("button", {name: "放入问题输入框", exact: true}).click();
        assert.equal(await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).inputValue(), EDITED_OCR);
        pass(viewport.width + "px OCR dialog, local-mode notice, and editable text transfer");

        await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).fill(QUESTION);
        await page.getByRole("button", {name: "发送问题", exact: true}).click();
        await page.waitForFunction(() => document.querySelectorAll(".prose-medical").length === 2);
        await page.waitForFunction(() => !document.querySelector(".stream-caret"));
        assert.equal(calls[1].question, QUESTION);
        assert.equal(calls[1].history.length, 1);
        assert.equal(calls[1].history[0].answer, ANSWER);
        pass(viewport.width + "px submitted follow-up retains synthetic history");

        await page.getByRole("button", {name: "新建会话", exact: true}).click();
        await page.getByRole("heading", {name: "输入一个医疗知识问题", exact: true}).waitFor();
        failNextChat = true;
        await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).fill("合成失败场景");
        await page.getByRole("button", {name: "发送问题", exact: true}).click();
        await page.getByRole("alert").filter({hasText: "本次请求暂时无法完成"}).waitFor();
        await page.getByRole("button", {name: "新建会话", exact: true}).click();
        await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).fill("合成恢复场景");
        await page.getByRole("button", {name: "发送问题", exact: true}).click();
        await page.getByText("合成页面验证回答，仅用于界面回归。", {exact: true}).waitFor();
        assert.deepEqual(calls.at(-1).history, []);
        pass(viewport.width + "px API failure feedback and recovery after reset");

        for (const emergencyQuestion of [EMERGENCY_QUESTION, LEGACY_EMERGENCY_QUESTION]) {
          await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).fill(emergencyQuestion);
          await page.getByRole("button", {name: "发送问题", exact: true}).click();
          const emergencyMessage = page.locator("article.message-enter").last();
          await emergencyMessage.getByText("请立即联系急救", {exact: true}).waitFor();
          await page.waitForFunction(() => !document.querySelector(".stream-caret"));
          assert.match(await emergencyMessage.innerText(), /120/);
          await emergencyMessage.getByText("紧急求助", {exact: true}).waitFor();
          assert.equal(await emergencyMessage.getByText(/^(安全|允许回答|附安全提示回答)$/).count(), 0);
          assert.doesNotMatch(await emergencyMessage.innerText(), /\d+%/);
          if (viewport.width < 1280) {
            await page.getByRole("button", {name: "打开证据检查器", exact: true}).click();
          }
          const emergencyPanel = page.getByRole("region", {name: "紧急求助提示", exact: true});
          await emergencyPanel.waitFor();
          assert.match(await emergencyPanel.innerText(), /120/);
          const panelContainer = emergencyPanel.locator("..");
          assert.doesNotMatch(await panelContainer.innerText(), /\d+%|允许回答|附安全提示回答|合成文档证据/);
          await panelContainer.getByText("0 次模型生成", {exact: true}).waitFor();
          await panelContainer.getByText("本次已直接显示紧急求助提示，无需等待资料检索或模型生成。", {exact: true}).waitFor();
          assert.equal(await page.getByRole("tab", {name: "证据", exact: true}).count(), 0);
          if (viewport.width < 1280) {
            await page.getByRole("button", {name: "关闭证据检查器", exact: true}).last().click();
          }
          pass(viewport.width + "px " + (emergencyQuestion === EMERGENCY_QUESTION
            ? "emergency message and panel show immediate help without probability"
            : "legacy emergency reason overrides stale safe label and confidence"));
        }

        await page.getByRole("textbox", {name: "医疗知识问题", exact: true}).fill(QUESTION);
        await page.getByRole("button", {name: "发送问题", exact: true}).click();
        const resumedMessage = page.locator("article.message-enter").last();
        await resumedMessage.getByText("合成页面验证回答，仅用于界面回归。", {exact: true}).waitFor();
        await page.waitForFunction(() => !document.querySelector(".stream-caret"));
        const emergencyHistory = calls.at(-1).history.at(-1);
        assert.equal(calls.at(-1).question, QUESTION);
        assert.equal(emergencyHistory.question, LEGACY_EMERGENCY_QUESTION);
        assert.equal(emergencyHistory.safety_level, "emergency");
        assert.equal(emergencyHistory.answer, EMERGENCY_ANSWER);
        await resumedMessage.getByText("安全", {exact: true}).waitFor();
        pass(viewport.width + "px ordinary follow-up normalizes legacy emergency history");

        await page.getByRole("button", {name: "新建会话", exact: true}).click();
        const composer = page.getByRole("textbox", {name: "医疗知识问题", exact: true});
        const send = page.getByRole("button", {name: "发送问题", exact: true});
        const panel = () => page.getByRole("region", {name: "回答证据", exact: true}).filter({visible: true});
        async function chooseMode(label) {
          await page.getByRole("button", {name: /^检索模式：.*查看说明$/}).click();
          await page.getByRole("dialog", {name: "检索模式", exact: true})
            .getByRole("button", {name: new RegExp("^" + label)}).click();
        }
        async function submitRound(question) {
          await composer.fill(question);
          await send.click();
          await page.getByText("合成证据回答 " + question, {exact: true}).waitFor();
          await page.waitForFunction(() => !document.querySelector(".stream-caret"));
          return page.locator("article.message-enter").filter({
            has: page.getByText("合成证据回答 " + question, {exact: true}),
          });
        }
        async function openRound(message) {
          await message.getByRole("button", {name: "查看证据", exact: true}).click();
          await panel().waitFor();
        }
        async function closeDrawer() {
          if (viewport.width < 1280) {
            await page.getByRole("button", {name: "关闭证据检查器", exact: true}).last().click();
          }
        }
        await chooseMode("局部");
        const firstRound = await submitRound(ROUND_ONE);
        assert.equal(calls.at(-1).mode, "local");
        await chooseMode("全局");
        const secondRound = await submitRound(ROUND_TWO);
        assert.equal(calls.at(-1).mode, "global");
        pass(viewport.width + "px mode selection reaches each request");

        await openRound(firstRound);
        await panel().getByLabel("当前证据对应问题", {exact: true}).filter({hasText: ROUND_ONE}).waitFor();
        await panel().getByText(ROUND_ONE + "文档", {exact: true}).waitFor();
        await panel().getByText(ROUND_ONE + "工具", {exact: true}).waitFor();
        assert.equal(await panel().getByText(ROUND_TWO + "文档", {exact: true}).count(), 0);
        await panel().getByRole("tab", {name: "图谱", exact: true}).click();
        assert.match(await panel().getByRole("img").getAttribute("aria-label"), /知识图谱/);
        assert.match(await panel().innerText(), new RegExp(ROUND_ONE + "实体甲"));
        await panel().getByRole("tab", {name: "引用", exact: true}).click();
        await panel().getByText(ROUND_ONE + ".md", {exact: true}).waitFor();
        await closeDrawer();
        await openRound(secondRound);
        await panel().getByText(ROUND_TWO + "文档", {exact: true}).waitFor();
        await panel().getByText(ROUND_TWO + "工具", {exact: true}).waitFor();
        assert.equal(await panel().getByText(ROUND_ONE + ".md", {exact: true}).count(), 0);
        await closeDrawer();
        pass(viewport.width + "px old and new answer evidence, graph, citations, and tools stay bound");

        await chooseMode("混合");
        await composer.fill(ROUND_PENDING);
        await send.click();
        await page.getByRole("button", {name: "停止生成", exact: true}).waitFor();
        if (viewport.width < 1280) {
          assert.equal(await page.getByRole("button", {name: "打开证据检查器", exact: true}).isDisabled(), true);
        } else {
          await panel().getByText("回答后在这里核查依据", {exact: true}).waitFor();
        }
        await openRound(firstRound);
        await panel().getByText(ROUND_ONE + "文档", {exact: true}).waitFor();
        assert.equal(typeof releasePending, "function");
        releasePending();
        await page.getByText("合成证据回答 " + ROUND_PENDING, {exact: true}).waitFor();
        await panel().getByLabel("当前证据对应问题", {exact: true}).filter({hasText: ROUND_ONE}).waitFor();
        assert.equal(await panel().getByText(ROUND_PENDING + "文档", {exact: true}).count(), 0);
        await closeDrawer();
        pass(viewport.width + "px reviewing old evidence survives a later answer finishing");

        await composer.fill(ROUND_FAILURE);
        await send.click();
        await page.locator("article.message-enter").last().getByRole("alert").waitFor();
        if (viewport.width < 1280) {
          assert.equal(await page.getByRole("button", {name: "打开证据检查器", exact: true}).isDisabled(), true);
        } else {
          await panel().getByText("回答后在这里核查依据", {exact: true}).waitFor();
          assert.equal(await panel().getByText(ROUND_ONE + "文档", {exact: true}).count(), 0);
        }
        const emptyRound = await submitRound(ROUND_EMPTY);
        await openRound(emptyRound);
        await panel().getByLabel("当前证据对应问题", {exact: true}).filter({hasText: ROUND_EMPTY}).waitFor();
        await panel().getByText("当前回答未产生可展示的结构化证据。", {exact: true}).waitFor();
        assert.equal(await panel().getByText(ROUND_ONE + "文档", {exact: true}).count(), 0);
        await closeDrawer();
        await page.getByRole("button", {name: "新建会话", exact: true}).click();
        if (viewport.width < 1280) {
          assert.equal(await page.getByRole("button", {name: "打开证据检查器", exact: true}).isDisabled(), true);
        } else {
          await panel().getByText("回答后在这里核查依据", {exact: true}).waitFor();
        }
        pass(viewport.width + "px failed, empty, and reset conversations do not reuse earlier evidence");

        releasePending = undefined;
        const pendingReady = new Promise((resolve) => { pendingReceived = resolve; });
        await composer.fill(ROUND_PENDING);
        await send.click();
        await page.getByRole("button", {name: "停止生成", exact: true}).waitFor();
        await pendingReady;
        assert.equal(typeof releasePending, "function");
        await page.getByRole("button", {name: "新建会话", exact: true}).click();
        await submitRound(ROUND_TWO);
        releasePending();
        await openRound(page.locator("article.message-enter").filter({
          has: page.getByText("合成证据回答 " + ROUND_TWO, {exact: true}),
        }));
        await panel().getByLabel("当前证据对应问题", {exact: true}).filter({hasText: ROUND_TWO}).waitFor();
        assert.equal(await page.getByText("合成证据回答 " + ROUND_PENDING, {exact: true}).count(), 0);
        await closeDrawer();
        pass(viewport.width + "px resetting an unfinished request keeps the new conversation independent");

        assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth));
        assert.deepEqual(errors, [], "Unexpected browser runtime errors");
        assert.deepEqual(unexpectedApi, [], "Unmocked API endpoint requested");
        pass(viewport.width + "px no runtime errors or unexpected API calls");
      } finally {
        await context.close();
      }
    }
  } finally {
    await browser.close();
  }
  console.log("Completed " + checks + " browser smoke checks using synthetic API fixtures.");
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
