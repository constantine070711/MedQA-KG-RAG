"use strict";
const assert=require("node:assert/strict"),fs=require("node:fs"),path=require("node:path");
const {chromium}=require("playwright");
const base=process.argv[2]||"http://127.0.0.1:3318",origin=new URL(base).origin;
assert.ok(["127.0.0.1","localhost"].includes(new URL(base).hostname));
const reading=JSON.parse(fs.readFileSync(path.join(__dirname,"../evaluation/v3_reading_fixture_2026-12-23.json"),"utf8"));
const actual=JSON.parse(fs.readFileSync(path.join(__dirname,"../evaluation/v3_public_features_accepted_2026-12-23.json"),"utf8"));
let checks=0;const pass=t=>{checks++;console.log("PASS "+t);};
async function main(){const browser=await chromium.launch({headless:true,channel:process.env.MEDQA_SMOKE_BROWSER_CHANNEL||"msedge"});
 try{for(const width of [1440,390,320]){
  const context=await browser.newContext({viewport:{width,height:960},reducedMotion:"reduce",serviceWorkers:"block"});const page=await context.newPage();page.setDefaultTimeout(8000);
  await context.addInitScript(()=>{window.__speech=[];window.__cancel=0;window.__utterance=null;
    Object.defineProperty(window,"SpeechSynthesisUtterance",{configurable:true,value:class{constructor(text){this.text=text;}}});
    Object.defineProperty(window,"speechSynthesis",{configurable:true,value:{getVoices:()=>[],addEventListener:()=>{},removeEventListener:()=>{},cancel:()=>{window.__cancel++;},speak:utterance=>{window.__speech.push(utterance.text);window.__utterance=utterance;}}});});
  const calls=[],errors=[],blocked=[];let fail=false,hold=false,release;
  page.on("pageerror",e=>errors.push(e.message));
  await context.route("**/*",async route=>{const req=route.request(),url=new URL(req.url()),headers={"access-control-allow-origin":origin,"access-control-allow-methods":"POST, GET, OPTIONS","access-control-allow-headers":"content-type,accept"};
    if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
    if(url.pathname==="/api/health")return route.fulfill({headers,json:{status:"synthetic"}});
    if(url.pathname==="/api/tools/execute")return route.fulfill({headers,json:{data:{entities:[]}}});
    if(url.pathname==="/api/topics"){const q=req.postDataJSON().question;return route.fulfill({headers,json:q.includes("高血压")?{...reading,topics:reading.topics.filter(t=>t.id==="hypertension"),relations:reading.relations.filter(r=>r.fact_id==="HTN-03")}:{schema_version:"1.0",topics:[],relations:[]}});}
    if(url.pathname==="/api/chat/stream"){const q=req.postDataJSON().question;calls.push({type:"chat",q});const response={question:q,answer:"合成回答，仅用于界面验证。",safety_level:"safe",reliability_decision:{decision:"allow"},fused_context:{evidence:[]}};return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body:"data: "+JSON.stringify({type:"final",response})+"\n\n"});}
    if(url.pathname==="/api/health-claims/check"){const payload=req.postDataJSON();calls.push({type:"check",payload});if(fail)return route.fulfill({status:503,headers,json:{}});if(hold)await new Promise(resolve=>{release=resolve;});return route.fulfill({headers,json:payload.statements[0].includes("完全不会")?actual.batches[4].result:actual.batches[0].result}).catch(()=>{});}
    if(url.origin===origin)return route.continue();blocked.push(url.pathname);return route.abort();
  });
  try{await page.goto(base,{waitUntil:"networkidle"});
    await page.getByRole("button",{name:"核实一段健康说法",exact:true}).click();let dialog=page.getByRole("dialog",{name:"核实一段健康说法",exact:true});
    const original=actual.batches[0].statements.join("\n");
    await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).fill(original);await dialog.getByRole("button",{name:"拆分并编辑待核实说法"}).click();
    assert.equal(calls.length,0);assert.equal(await dialog.getByRole("textbox",{name:/^说法 /}).count(),3);pass(width+"px split drafts remain editable and send nothing until confirmed");
    await dialog.getByRole("button",{name:"确认说法并核实"}).click();await dialog.getByRole("region",{name:"健康说法核实结果"}).waitFor();
    assert.deepEqual(calls.at(-1).payload,{statements:actual.batches[0].statements});
    for(const label of ["机器判断原文支持","当前原文不足以支持"])await dialog.getByText(label,{exact:true}).first().waitFor();
    const compare=dialog.locator("summary").first();await compare.click();assert.ok(await dialog.getByRole("link",{name:"打开原始出处"}).first().getAttribute("href"));
    await page.screenshot({path:path.join(__dirname,"../docs/images/v3-health-check-"+width+".png"),fullPage:true});await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).fill(actual.batches[4].statements[0]);await dialog.getByRole("button",{name:"拆分并编辑待核实说法"}).click();await dialog.getByRole("button",{name:"确认说法并核实"}).click();await dialog.getByText("机器提示存在冲突",{exact:true}).waitFor();
    pass(width+"px explicit checks show supported conflict insufficient and exact source");
    await dialog.getByRole("textbox",{name:"说法 1",exact:true}).fill("高血压通常没有不舒服。");assert.equal(await dialog.getByRole("region",{name:"健康说法核实结果"}).count(),0);pass(width+"px editing invalidates previous result");
    fail=true;await dialog.getByRole("button",{name:"确认说法并核实"}).click();await dialog.getByRole("alert").waitFor();assert.match(await dialog.getByRole("textbox",{name:"说法 1",exact:true}).inputValue(),/高血压/);fail=false;pass(width+"px failed check preserves input with explicit incomplete state");
    hold=true;await dialog.getByRole("button",{name:"确认说法并核实"}).click();await dialog.getByRole("button",{name:"停止核实"}).click();if(release)release();hold=false;await dialog.getByText("本次已停止，尚未获得核实结果。").waitFor();pass(width+"px cancelled check rejects stale response");
    await page.keyboard.press("Escape");await page.getByRole("button",{name:"核实一段健康说法",exact:true}).click();dialog=page.getByRole("dialog",{name:"核实一段健康说法",exact:true});assert.equal(await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).inputValue(),"");
    await dialog.getByRole("button",{name:"先从图片识别文字"}).click();let ocr=page.getByRole("dialog",{name:"药盒 / 报告文字识别"});await ocr.getByRole("textbox",{name:"识别文字",exact:true}).fill("高血压通常没有症状。");await ocr.getByRole("button",{name:"放入问题输入框"}).click();dialog=page.getByRole("dialog",{name:"核实一段健康说法",exact:true});assert.equal(await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).inputValue(),"高血压通常没有症状。");
    for(let i=0;i<7;i++){await page.keyboard.press("Tab");assert.ok(await dialog.evaluate(el=>el.contains(document.activeElement)));}await page.keyboard.press("Escape");pass(width+"px OCR reviewed text returns to checker without auto-send and dialog contains keyboard focus");
    const input=page.getByRole("textbox",{name:"医疗知识问题",exact:true});await input.fill("高血压和脑卒中有什么关系");await page.getByRole("button",{name:"发送问题",exact:true}).click();
    const topic=page.getByRole("region",{name:"专题通俗说明与关系"});await topic.waitFor();await topic.getByText(reading.topics[0].scope,{exact:false}).waitFor();
    await topic.getByRole("button",{name:"朗读简明说明",exact:true}).click();assert.match((await page.evaluate(()=>window.__speech.at(-1))),/不能|不提供/);
    const cancelled=await page.evaluate(()=>window.__cancel);await topic.getByRole("button",{name:"详细资料与原文",exact:true}).click();assert.ok(await page.evaluate(()=>window.__cancel)>cancelled);
    await topic.getByText(reading.topics[0].facts[0].quote,{exact:true}).waitFor();pass(width+"px simple and detailed reading preserve qualifiers and source; switching stops voice");
    await topic.getByText("高血压 → 脑卒中 · 风险增加",{exact:true}).click();await topic.getByText("风险增加，不表示必然结果或个体因果诊断",{exact:true}).waitFor();pass(width+"px relation meaning and exact original are accessible");
    await topic.getByRole("button",{name:"朗读详细资料",exact:true}).click();await page.evaluate(()=>window.__utterance.onerror());await page.getByText("朗读未完成，请重试或继续阅读文字。",{exact:true}).waitFor();pass(width+"px speech failure is visible and preserves readable text");
    await page.getByRole("button",{name:"高级设置",exact:true}).click();await page.getByRole("combobox",{name:"阅读字号",exact:true}).selectOption("24px");await page.keyboard.press("Escape");
    assert.equal(await topic.evaluate(el=>getComputedStyle(el).fontSize),"24px");assert.equal(await page.locator(".prose-medical").first().evaluate(el=>getComputedStyle(el).fontSize),"24px");assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await topic.scrollIntoViewIfNeeded();await topic.getByRole("button",{name:"简明说明",exact:true}).click();await page.screenshot({path:path.join(__dirname,"../docs/images/v3-reading-"+width+".png"),fullPage:true});await topic.getByRole("button",{name:"详细资料与原文",exact:true}).click();pass(width+"px largest reading size without horizontal overflow");
    await topic.getByRole("button",{name:"朗读详细资料",exact:true}).click();await input.fill("普通感冒");await page.getByRole("button",{name:"发送问题",exact:true}).click();await page.waitForFunction(()=>!document.querySelector(".stream-caret"));assert.equal(await page.locator("article.message-enter").last().getByRole("region",{name:"专题通俗说明与关系"}).count(),0);
    await page.getByRole("button",{name:"新建会话",exact:true}).click();assert.equal(await page.getByRole("region",{name:"专题通俗说明与关系"}).count(),0);pass(width+"px new question and reset stop voice and isolate topic evidence");
    assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);pass(width+"px no runtime errors or unintended external calls");
  }finally{if(release)release();await context.close();}
 }
 const unsupported=await browser.newContext();const fallback=await unsupported.newPage();
 await unsupported.addInitScript(()=>{Object.defineProperty(window,"speechSynthesis",{value:undefined,configurable:true});delete window.speechSynthesis;Object.defineProperty(window,"SpeechSynthesisUtterance",{value:undefined,configurable:true});delete window.SpeechSynthesisUtterance;});
 await unsupported.route("**/*",async route=>{const url=new URL(route.request().url()),headers={"access-control-allow-origin":origin,"access-control-allow-methods":"POST,GET,OPTIONS","access-control-allow-headers":"content-type,accept"};
 if(route.request().method()==="OPTIONS")return route.fulfill({status:204,headers});
 if(url.pathname==="/api/health")return route.fulfill({headers,json:{status:"synthetic"}});
 if(url.pathname==="/api/topics")return route.fulfill({headers,json:reading});
 if(url.pathname==="/api/chat/stream"){const response={question:"高血压",answer:"Synthetic fallback check",safety_level:"safe",reliability_decision:{decision:"allow"}};return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body:"data: "+JSON.stringify({type:"final",response})+"\n\n"});}
 if(url.origin===origin)return route.continue();return route.abort();});
 await fallback.goto(base);await fallback.getByRole("textbox",{name:"医疗知识问题",exact:true}).fill("高血压");await fallback.getByRole("button",{name:"发送问题",exact:true}).click();await fallback.getByText("当前浏览器不支持朗读，仍可阅读和调整字号。",{exact:true}).waitFor();pass("unsupported speech keeps textual topic and explicit fallback");await unsupported.close();
 }finally{await browser.close();}console.log("Completed "+checks+" batch10 browser checks. Synthetic API responses, stored development fixtures and speech stub; no real OCR or audio output.");}
main().catch(e=>{console.error(e);process.exitCode=1;});
