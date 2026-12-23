#!/usr/bin/env node
"use strict";

// Production UI checks with synthetic data only. No models, uploads or external links are requested.
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const path = require("node:path");
const {chromium} = require("playwright");
const base = process.argv[2] || "http://127.0.0.1:3317";
const origin = new URL(base);
assert.ok(["localhost", "127.0.0.1"].includes(origin.hostname));
let checks = 0;
const pass = name => { checks++; console.log("PASS " + name); };

function responseFor(question) {
  const answer = "🧪这是一段合成结论。[来源: synthetic.md]";
  const excerpt = "🧪合成原文，只用于验证界面状态。";
  const state = question.includes("冲突") ? "contradicted" : question.includes("不足") ? "insufficient" : /未核验|核验异常/.test(question) ? "unverified" : "supported";
  const verification = {status: state, method: "llm_source_entailment_v1", rationale: "这是合成判断理由，不代表实际医学核验。", quote: {source_id: "S1", text: excerpt, start: 0, end: Array.from(excerpt).length}};
  const source = {id: "S1", evidence_id: "chunk::synthetic", kind: "lightrag_chunk", text_kind: "document_excerpt", excerpt, excerpt_truncated: false, source_file: "synthetic.md", provenance: [], location: {chunk_id: "synthetic", page: null, section: null, start: 0, end: Array.from(excerpt).length, offset_basis: "returned_chunk"}, metadata: {title: "合成来源标题", institution: null, version: null, published_at: null, url: null}};
  if (question.includes("无效链接")) source.metadata.url = "javascript:alert(1)";
  if (question.includes("有效链接")) source.metadata.url = "https://example.org/synthetic";
  if (question.includes("过期链接")) {source.metadata.url = "https://example.org/expired"; source.metadata.link_status = "expired";}
  if (question.includes("伪造摘录")) verification.quote.text = "不存在的摘录";
  const claim = {id: "C1", text: answer, start: 0, end: Array.from(answer).length, evidence_links: question.includes("无关联") ? [] : [{source_id: "S1", basis: "explicit_source_tag", citation: "[来源: synthetic.md]", verification}], unresolved_citations: [], verification, applicability: {status: "not_assessed", limitations: []}};
  if (question.includes("错位")) claim.start = 2;
  if (question.includes("资料截取")) source.excerpt_truncated = true;
  return {question, answer, safety_level: "safe", reliability_decision: {decision: "allow"}, fused_context: {evidence: [{id:"chunk::synthetic",kind:"lightrag_chunk",name:"合成来源标题",payload:{content:excerpt,file_path:"synthetic.md"}}]}, citations: {reference_items: []}, errors: [], answer_evidence: {schema_version: "1.0", status: "ready", offset_unit: "unicode_code_point", answer_sha256: createHash("sha256").update(answer).digest("hex"), retrieval_state: "available", claims: [claim], sources: [source], extraction: {method: "sentence_candidates_v1", candidate_count: 1, returned_count: 1, truncated: false, source_count: 1, sources_truncated: false}, limitations: [], verification_run: {state: question.includes("核验异常") ? "error" : state === "unverified" ? "disabled" : "completed", method: "llm_source_entailment_v1", total_pairs: 1, checked_pairs: 1, model_calls: 1, counts: {}, limitations: []}}};
}

async function main() {
  const browser = await chromium.launch({headless: true, channel: process.env.MEDQA_SMOKE_BROWSER_CHANNEL || "msedge"});
  for (const viewport of [{width:1440,height:1000},{width:1024,height:900},{width:768,height:1024},{width:390,height:844},{width:320,height:740},{width:844,height:390}]) {
    const context = await browser.newContext({viewport, reducedMotion: "reduce", serviceWorkers: "block"});
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const calls = [], errors = [], blocked = []; let failCatalog = false;
    page.on("pageerror", error => errors.push(error.message));
    await context.route("**/*", async route => {
      const url = new URL(route.request().url());
      const headers = {"access-control-allow-origin": origin.origin, "access-control-allow-methods": "GET, POST, OPTIONS", "access-control-allow-headers": "content-type,accept"};
      if (route.request().method() === "OPTIONS") return route.fulfill({status:204,headers});
      if(url.pathname==="/api/topics")return route.fulfill({headers,json:{schema_version:"1.0",topics:[],relations:[]}});
    if (url.pathname === "/api/health") return route.fulfill({headers,json:{status:"synthetic"}});
      if (url.pathname === "/api/sources" && failCatalog) return route.fulfill({status:503,headers,json:{detail:"synthetic"}});
      if (url.pathname === "/api/sources") return route.fulfill({headers,json:{sources:[{id:"synthetic.md",title:"合成清单资料",institution:null,version:null,published_at:null,url:null,curated_updated_at:"2026-01-01",usage_conditions:"合成声明",applicability:"知识学习",review_status:"not_professionally_reviewed"}], limitations:["合成目录，不表示临床资料。"]}});
      if (url.pathname === "/api/tools/execute") return route.fulfill({headers,json:{data:{entities:[]}}});
      if (url.pathname === "/api/chat/stream") {
        const request = route.request().postDataJSON(); calls.push(request);
        const response = responseFor(request.question);
        const body = [{type:"answer_delta",delta:response.answer},{type:"final",response}].map(event => "data: "+JSON.stringify(event)+"\n\n").join("");
        return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body});
      }
      if (url.origin === origin.origin) return route.continue();
      blocked.push(url.origin + url.pathname); return route.abort();
    });
    try {
      await page.goto(base,{waitUntil:"networkidle"});
      await page.getByRole("heading",{name:"看懂健康知识，查到回答依据"}).waitFor();
      assert.equal(await page.getByRole("button",{name:/^检索模式：/}).count(),0);
      assert.ok(await page.getByRole("button",{name:"从药盒或报告识别文字"}).isVisible());
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      const undersized = await page.locator("button:visible").evaluateAll(items => items.filter(node => !node.disabled && (node.getBoundingClientRect().height < 44 || node.getBoundingClientRect().width < 44)).map(node => node.getAttribute("aria-label") || node.textContent));
      assert.deepEqual(undersized,[]);
      const contrast = await page.evaluate(() => {
        const css = getComputedStyle(document.documentElement);
        const luminance = hex => {const channels = hex.trim().replace("#","").replace(/^([0-9a-f])([0-9a-f])([0-9a-f])$/i,"$1$1$2$2$3$3").match(/../g).map(x => parseInt(x,16)/255).map(x => x <= .04045 ? x/12.92 : ((x+.055)/1.055)**2.4); return channels[0]*.2126+channels[1]*.7152+channels[2]*.0722;};
        const ratios = ["--ink","--ink-soft","--ink-faint","--primary","--evidence","--caution","--danger"].map(key => {const a=luminance(css.getPropertyValue(key)), b=luminance(css.getPropertyValue("--surface")); return (Math.max(a,b)+.05)/(Math.min(a,b)+.05);});
        return Math.min(...ratios);
      });
      assert.ok(contrast >= 4.5);
      pass(viewport.width+"px 44px controls and text token contrast");
      if (viewport.width === 1440 || viewport.width === 390) await page.screenshot({path:path.join(__dirname,"../docs/images/v3-home-"+viewport.width+".png"),fullPage:true});
      pass(viewport.width+"px purpose, task entries, privacy and layout");

      const catalogButton = page.getByRole("button",{name:"查看资料来源与范围"});
      await catalogButton.click();
      let dialog = page.getByRole("dialog",{name:"资料来源清单",exact:true});
      await dialog.getByText("合成清单资料 · 尚无专业复核记录",{exact:true}).click();
      await dialog.getByText("原始链接未提供或格式无效。",{exact:true}).waitFor();
      await page.keyboard.press("Escape");
      assert.ok(await catalogButton.evaluate(node => node === document.activeElement));
      await page.addStyleTag({content: "html { zoom: 2; }"});
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await page.addStyleTag({content: "html { zoom: 1; }"});
      pass(viewport.width+"px 200 percent page zoom reflow");
      pass(viewport.width+"px source catalog and focus restoration");
      failCatalog = true; await catalogButton.click();
      await page.getByRole("dialog",{name:"资料来源清单",exact:true}).getByRole("alert").waitFor();
      await page.keyboard.press("Escape"); failCatalog = false;
      pass(viewport.width+"px source catalog failure is explicit");

      await page.getByText("提问与图片的数据去向",{exact:true}).click();
      await page.getByText(/新建会话不会删除服务端记录/).waitFor();
      await page.getByText("提问与图片的数据去向",{exact:true}).click();
      await page.getByRole("button",{name:"从药盒或报告识别文字"}).click();
      dialog = page.getByRole("dialog",{name:"药盒 / 报告文字识别"});
      await dialog.getByText(/点击识别会将图片传到后端和模型服务/).waitFor();
      await dialog.getByRole("radio",{name:/AI 识图/}).focus(); await page.keyboard.press("ArrowRight");
      await dialog.getByText(/切换模式不会撤回已上传的图片/).waitFor();
      for (let i=0;i<18;i++) {await page.keyboard.press("Tab"); assert.ok(await dialog.evaluate(node => node.contains(document.activeElement)));}
      await page.keyboard.press("Escape");
      assert.equal(calls.length,0);
      pass(viewport.width+"px image data notice, keyboard containment, no unintended send");

      const cases = [["合成支持","机器判断原文支持"],["合成冲突","机器提示存在冲突"],["合成不足","当前原文不足以支持"],["合成未核验","尚未核验"],["合成伪造摘录","尚未核验"],["合成资料截取","尚未核验"],["合成核验异常","尚未核验"],["合成无关联","尚未核验"],["合成无效链接","机器判断原文支持"],["合成过期链接","机器判断原文支持"],["合成有效链接","机器判断原文支持"]];
      for (const [question,label] of cases) {
        await page.getByRole("textbox",{name:"医疗知识问题",exact:true}).fill(question);
        await page.getByRole("button",{name:"发送问题",exact:true}).click();
        const answer = page.locator("article.message-enter").last();
        await answer.getByRole("region",{name:"逐条回答依据"}).waitFor();
        await answer.getByText("选择要核查的结论",{exact:true}).click();
        const trigger = answer.getByRole("button",{name:"查看结论 1 的原文"});
        await trigger.focus(); await page.keyboard.press("Enter");
        dialog = page.getByRole("dialog",{name:"结论与原文",exact:true});
        await dialog.getByText(label,{exact:true}).first().waitFor();
        await dialog.getByText(question,{exact:true}).waitFor();
        if (question.includes("无关联")) await dialog.getByText(/尚未关联到具体原文/).waitFor();
        else {
          await dialog.getByText("机构未提供",{exact:true}).waitFor();
          await dialog.getByText("版本未提供",{exact:true}).waitFor();
          await dialog.getByText("日期未提供",{exact:true}).waitFor();
        }
        if (question.includes("无效链接")) {await dialog.getByText("来源链接格式无效，无法打开。").waitFor(); assert.equal(await dialog.locator("a").count(),0);}
        if (question.includes("过期链接")) {await dialog.getByText(/来源链接已标记失效或过期/).waitFor(); assert.equal(await dialog.locator("a").count(),0);}
        if (question.includes("有效链接")) assert.equal(await dialog.getByRole("link").getAttribute("href"),"https://example.org/synthetic");
        if (question === "合成冲突" && viewport.width === 1440) await page.screenshot({path:path.join(__dirname,"../docs/images/v3-claim-detail.png"),fullPage:true});
        await page.keyboard.press("Escape");
        assert.ok(await trigger.evaluate(node => node === document.activeElement));
        pass(viewport.width+"px "+question+" exact evidence, metadata and keyboard");
      }
      const first = page.locator("article.message-enter").filter({has:page.getByRole("region",{name:"逐条回答依据"})}).first();
      await first.getByRole("button",{name:"查看结论 1 的原文"}).click();
      await page.getByRole("dialog",{name:"结论与原文"}).getByText("合成支持",{exact:true}).waitFor();
      await page.keyboard.press("Escape");
      pass(viewport.width+"px old answer claim remains bound");
      await page.getByRole("textbox",{name:"医疗知识问题",exact:true}).fill("合成错位");
      await page.getByRole("button",{name:"发送问题",exact:true}).click();
      await page.waitForFunction(() => !document.querySelector(".stream-caret"));
      assert.equal(await page.locator("article.message-enter").last().getByRole("region",{name:"逐条回答依据"}).count(),0);
      assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      pass(viewport.width+"px stale claim blocked, no runtime errors or external requests");
    } finally {await context.close();}
  }
  await browser.close();
  console.log("Completed "+checks+" v3 review checks using synthetic data.");
}
main().catch(error => {console.error(error);process.exit(1);});
