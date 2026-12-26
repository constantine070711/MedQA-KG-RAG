"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");
const {chromium} = require("playwright");
const base = process.argv[2] || "http://127.0.0.1:3317";
const origin = new URL(base).origin;
assert.ok(["127.0.0.1", "localhost"].includes(new URL(base).hostname));
let checks = 0;
function pass(text) {checks++; console.log("PASS " + text);}
async function main() {
 const browser = await chromium.launch({headless:true, channel:process.env.MEDQA_SMOKE_BROWSER_CHANNEL || "msedge"});
 try {
  for (const viewport of [{width:1440,height:1000},{width:390,height:844}]) {
   const context = await browser.newContext({viewport, reducedMotion:"reduce",serviceWorkers:"block"});
   const page = await context.newPage(); page.setDefaultTimeout(8000);
   const calls=[], uploads=[], errors=[], blocked=[]; let attempt=0, holdOcr=false, releaseOcr, releaseChat;
   page.on("pageerror",error=>errors.push(error.message));
   await context.addInitScript(()=>{window.__copied="";Object.defineProperty(navigator,"clipboard",{value:{writeText:async text=>{window.__copied=text;}}});});
   await context.route("**/*", async route=>{
    const req=route.request(), url=new URL(req.url());
    const headers={"access-control-allow-origin":origin,"access-control-allow-methods":"GET, POST, OPTIONS","access-control-allow-headers":"content-type,accept"};
    if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
    if(url.pathname==="/api/topics")return route.fulfill({headers,json:{schema_version:"1.0",topics:[],relations:[]}});
    if(url.pathname==="/api/health")return route.fulfill({headers,json:{status:"synthetic"}});
    if(url.pathname==="/api/tools/execute")return route.fulfill({headers,json:{data:{entities:[]}}});
    if(url.pathname==="/api/chat/stream") {
     const payload=req.postDataJSON();calls.push(payload); attempt++;
     if(attempt===1)return route.fulfill({status:503,headers,json:{detail:"synthetic failure"}});
     if(payload.question==="合成连接中断") return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body:'data: {"type":"answer_delta","delta":"未完整内容"}\n\n'});
     if(payload.question==="合成取消") {await new Promise(resolve=>{releaseChat=resolve;});return route.abort().catch(()=>{});}
     const response={question:payload.question,answer:"合成完整回答："+payload.question,safety_level:"safe",retrieval_mode:payload.mode,reliability_decision:{decision:"allow"},fused_context:{evidence:[]}};
     return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body:"data: "+JSON.stringify({type:"final",response})+"\n\n"});
    }
    if(url.pathname==="/api/vision/extract") {
     const body=req.postDataBuffer(), boundary=req.headers()["content-type"].split("boundary=")[1];
     const start=body.indexOf(Buffer.from("\r\n\r\n"))+4, end=body.indexOf(Buffer.from("\r\n--"+boundary),start);
     uploads.push({header:body.subarray(0,start).toString(),image:body.subarray(start,end).toString("base64")});
     if(holdOcr)await new Promise(resolve=>{releaseOcr=resolve;});
     return route.fulfill({headers,json:{text:"合成识别文字，仅用于工程检查"}}).catch(()=>{});
    }
    if(url.origin===origin)return route.continue();
    blocked.push(url.origin+url.pathname);return route.abort();
   });
   try {
    await page.goto(base,{waitUntil:"networkidle"});
    const input=page.getByRole("textbox",{name:"健康知识问题",exact:true});
    const send=page.getByRole("button",{name:"发送问题",exact:true});
    await input.fill("合成失败重试");await send.click();
    const retry=page.getByRole("button",{name:"重试本次问题",exact:true}).last();await retry.waitFor();
    assert.equal(await input.inputValue(),"合成失败重试");pass(viewport.width+"px failure preserves question and retry");
    await page.getByRole("button",{name:"高级设置",exact:true}).click();
    const advanced=page.getByRole("dialog",{name:"高级设置",exact:true});
    if(viewport.width===1440) await advanced.getByRole("button",{name:"局部",exact:true}).click();
    else {await advanced.getByRole("button",{name:/^检索模式：/}).click();await advanced.getByRole("button",{name:/局部 聚焦问题/}).click();}
    await page.keyboard.press("Escape");
    await retry.click();await page.getByText("合成完整回答：合成失败重试",{exact:true}).waitFor();
    assert.deepEqual(calls[1],calls[0]);pass(viewport.width+"px retry keeps original mode/history without failed turns");
    await page.getByRole("button",{name:"整理就医或药师沟通清单"}).click();
    let dialog=page.getByRole("dialog",{name:"就医与药师沟通清单",exact:true});
    await dialog.getByRole("textbox",{name:"需要说明的情况",exact:true}).fill("时间不确定，等待医生确认");
    await dialog.getByRole("textbox",{name:"准备询问的问题",exact:true}).fill("是否需要补充检查？");
    await dialog.getByRole("button",{name:"复制沟通清单"}).click();
    const copied=await page.evaluate(()=>window.__copied);
    assert.match(copied,/用户输入，尚未核实/);assert.match(copied,/时间不确定/);assert.match(copied,/是否需要补充检查/);assert.match(copied,/不提供诊断/);
    assert.equal(calls.length,2);await page.screenshot({path:path.join(__dirname,"../docs/images/v3-checklist-"+viewport.width+".png"),fullPage:true});
    await page.keyboard.press("Escape");await page.getByRole("button",{name:"整理就医或药师沟通清单"}).click();
    dialog=page.getByRole("dialog",{name:"就医与药师沟通清单",exact:true});assert.equal(await dialog.getByRole("textbox",{name:"需要说明的情况",exact:true}).inputValue(),"");await page.keyboard.press("Escape");
    pass(viewport.width+"px checklist editable, labeled, copyable, local and cleared on close");
    await input.fill("合成连接中断");await send.click();await retry.waitFor();assert.equal(await input.inputValue(),"合成连接中断");
    assert.equal(await page.locator("article.message-enter").last().getByRole("button",{name:"整理就医或药师沟通清单"}).count(),0);
    pass(viewport.width+"px truncated stream is incomplete and has no completed-response actions");
    await input.fill("合成取消");const cancelCalls=calls.length+1;
    await Promise.all([page.waitForRequest(req=>req.method()==="POST" && req.url().endsWith("/api/chat/stream")),send.click()]);
    await page.getByRole("button",{name:"停止生成",exact:true}).click();
    if(releaseChat)releaseChat();await page.getByText("本次已停止，尚未获得完整回答。",{exact:true}).waitFor();
    assert.equal(calls.length,cancelCalls);assert.equal(await input.inputValue(),"合成取消");pass(viewport.width+"px cancel preserves original input with incomplete state");
    await page.getByRole("button",{name:"本次问题",exact:true}).click();
    await page.getByText("清空当前会话",{exact:true}).click();await page.getByRole("button",{name:"确认清空",exact:true}).click();assert.equal(await input.inputValue(),"");assert.equal(await page.locator("article.message-enter").count(),0);
    pass(viewport.width+"px reset clears conversation and draft");
    await page.getByRole("button",{name:"识别药盒或化验单图片"}).click();
    dialog=page.getByRole("dialog",{name:"药盒 / 报告文字识别"});
    const data=await page.evaluate(()=>{const c=document.createElement("canvas");c.width=120;c.height=80;const g=c.getContext("2d");g.fillStyle="#ffffff";g.fillRect(0,0,120,80);g.fillStyle="#ff0000";g.fillRect(0,0,25,25);return c.toDataURL().split(",")[1];});
    const fixture={name:"synthetic-original-private-marker.png",mimeType:"image/png",buffer:Buffer.from(data,"base64")};
    await dialog.locator("input[type=file]").setInputFiles(fixture);
    await dialog.getByRole("button",{name:"手动遮挡敏感信息"}).click();
    await dialog.getByRole("button",{name:"遮挡整张",exact:true}).waitFor({state:"visible"});
    const canvas=dialog.getByLabel("拖动以遮挡图片区域");await page.waitForFunction(()=>document.querySelector("canvas")?.width===120);
    const box=await canvas.boundingBox();await page.mouse.move(box.x+2,box.y+2);await page.mouse.down();await page.mouse.move(box.x+box.width/2,box.y+box.height/2);await page.mouse.up();
    await dialog.getByText("已遮挡 1 处。",{exact:false}).waitFor();
    await page.screenshot({path:path.join(__dirname,"../docs/images/v3-redaction-"+viewport.width+".png"),fullPage:true});
    await dialog.getByRole("button",{name:"保存遮挡并预览"}).click();await dialog.getByText("redacted-image.png",{exact:true}).waitFor();
    const before=uploads.length;
    await dialog.getByRole("button",{name:"AI 识别图片",exact:true}).click();
    await dialog.getByRole("textbox",{name:"识别文字",exact:true}).waitFor();
    await page.waitForFunction(()=>[...document.querySelectorAll("textarea")].some(t=>t.value.includes("合成识别文字")));
    assert.equal(uploads.length,before+1);assert.match(uploads.at(-1).header,/redacted-image.png/);assert.doesNotMatch(uploads.at(-1).header,/private-marker/);
    const pixels=await page.evaluate(async b64=>{const binary=atob(b64),bytes=Uint8Array.from(binary,c=>c.charCodeAt(0));const bitmap=await createImageBitmap(new Blob([bytes],{type:"image/png"}));const c=document.createElement("canvas");c.width=bitmap.width;c.height=bitmap.height;const g=c.getContext("2d");g.drawImage(bitmap,0,0);return {masked:[...g.getImageData(10,10,1,1).data],outside:[...g.getImageData(100,60,1,1).data]};},uploads.at(-1).image);
    assert.deepEqual(pixels.masked,[0,0,0,255]);assert.deepEqual(pixels.outside,[255,255,255,255]);
    pass(viewport.width+"px opaque redaction changes actual uploaded pixels, strips original filename, preserves outside region");
    await dialog.getByRole("button",{name:"清除图片和识别文字"}).click();
    assert.equal(await dialog.locator("img").count(),0);assert.equal(await dialog.getByRole("textbox",{name:"识别文字",exact:true}).inputValue(),"");pass(viewport.width+"px clear removes image preview and OCR text");
    await dialog.locator("input[type=file]").setInputFiles(fixture);holdOcr=true;
    await dialog.getByRole("button",{name:"AI 识别图片",exact:true}).click();
    await page.waitForFunction(()=>[...document.querySelectorAll("span")].some(n=>n.textContent.includes("正在上传图片")));
    await dialog.getByRole("button",{name:"清除图片和识别文字"}).click();
    if(releaseOcr)releaseOcr();holdOcr=false;await page.waitForTimeout(150);
    assert.equal(await dialog.getByRole("textbox",{name:"识别文字",exact:true}).inputValue(),"");assert.equal(await dialog.locator("img").count(),0);
    pass(viewport.width+"px clearing aborts pending OCR and rejects stale results");
    await page.keyboard.press("Escape");assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));pass(viewport.width+"px no overflow, runtime errors or unapproved external calls");
   } finally {if(releaseChat)releaseChat();if(releaseOcr)releaseOcr();await context.close();}
  }
 } finally {await browser.close();}
 console.log("Completed "+checks+" batch9 browser checks; synthetic API and generated image only.");
}
main().catch(error=>{console.error(error);process.exitCode=1;});
