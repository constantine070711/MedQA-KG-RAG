"use strict";
// Boundary and recovery UI checks with explicitly synthetic HTTP fixtures.
const {chromium}=require("playwright"),fs=require("node:fs"),assert=require("node:assert/strict");
const base=process.argv[2],out=process.argv[3],origin=new URL(base).origin;
assert.ok(["localhost","127.0.0.1"].includes(new URL(base).hostname));assert.ok(out&&!fs.existsSync(out));
const fixture=JSON.parse(fs.readFileSync("evaluation/v3_population_reading_fixture_2026-12-24.json","utf8"));
async function main(){const browser=await chromium.launch({headless:true,channel:"msedge"});const checks=[];
try{for(const width of [1440,390,320]){const context=await browser.newContext({viewport:{width,height:900},reducedMotion:"reduce"});const page=await context.newPage();const errors=[];page.on("pageerror",e=>errors.push(e.message));
await context.route("**/*",async route=>{const req=route.request(),u=new URL(req.url()),headers={"access-control-allow-origin":origin,"access-control-allow-methods":"GET,POST,OPTIONS","access-control-allow-headers":"content-type,accept"};
if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
if(u.pathname==="/api/health")return route.fulfill({headers,json:{status:"synthetic"}});
if(u.pathname==="/api/topics")return route.fulfill({headers,json:fixture});
if(u.pathname==="/api/chat/stream")return route.fulfill({headers:{...headers,"content-type":"text/event-stream"},body:'data: '+JSON.stringify({type:"final",response:{question:"糖尿病",answer:"合成回答，仅验证范围提示。",safety_level:"safe",fused_context:{evidence:[]}}})+'\n\n'});
if(u.pathname==="/api/health-claims/check")return route.fulfill({status:504,headers,json:{detail:"synthetic timeout"}});
if(u.origin===origin)return route.continue();return route.abort();});
try{await page.goto(base);const pass=name=>checks.push({width,name,passed:true});await page.getByRole("textbox",{name:"医疗知识问题",exact:true}).fill("糖尿病");await page.getByRole("button",{name:"发送问题",exact:true}).click();await page.getByRole("complementary",{name:"专题覆盖提醒"}).waitFor();assert.equal(await page.getByRole("region",{name:"专题通俗说明与关系"}).count(),0);pass("ambiguous population has coverage note and no wrong topic");
await page.getByRole("button",{name:"高级设置",exact:true}).click();await page.getByRole("button",{name:"核实一段健康说法",exact:true}).click();let dialog=page.getByRole("dialog",{name:"核实一段健康说法",exact:true});const draft="高血压通常没有症状。";await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).fill(draft);await dialog.getByRole("button",{name:"先从图片识别文字"}).click();await page.getByRole("button",{name:"关闭图片识别",exact:true}).click();dialog=page.getByRole("dialog",{name:"核实一段健康说法",exact:true});assert.equal(await dialog.getByRole("textbox",{name:"待核实文字",exact:true}).inputValue(),draft);pass("cancelled image handoff restores draft");
await dialog.getByRole("button",{name:"拆分并编辑待核实说法"}).click();await dialog.getByRole("button",{name:"确认说法并核实"}).click();await dialog.getByRole("alert").waitFor();assert.match(await dialog.getByRole("alert").innerText(),/等待过久/);assert.equal(await dialog.getByRole("textbox",{name:"说法 1",exact:true}).inputValue(),draft);pass("timeout explains incomplete result and preserves editable input");
await page.keyboard.press("Escape");await page.getByRole("button",{name:"新建会话",exact:true}).click();assert.equal(await page.getByRole("complementary",{name:"专题覆盖提醒"}).count(),0);pass("reset removes coverage notes");assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));assert.deepEqual(errors,[]);pass("no horizontal overflow or runtime errors");
}finally{await context.close();}}}finally{await browser.close();fs.writeFileSync(out,JSON.stringify({scope:"Synthetic HTTP boundary/recovery UI, Edge",checks},null,2));}console.log("Completed product browser checks: "+checks.length);}
main().catch(e=>{console.error(e);process.exitCode=1;});
