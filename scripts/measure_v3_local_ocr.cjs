"use strict";
// Actual browser OCR of generated nonmedical text; provider APIs are blocked.
const fs=require("node:fs"),assert=require("node:assert/strict"),{chromium}=require("playwright");
const base=process.argv[2]||"http://127.0.0.1:3318",output=process.argv[3];
assert.ok(output&&!fs.existsSync(output));assert.ok(["localhost","127.0.0.1"].includes(new URL(base).hostname));
async function main(){const browser=await chromium.launch({headless:true,channel:"msedge"});const context=await browser.newContext({serviceWorkers:"block"});const page=await context.newPage();const downloads=[],failures=[];
 const report={scope:"Fresh browser context, actual Tesseract local OCR with generated English text; no patient data or model call",downloads,failures,limits:"45 second recognition wait; first-context cache, not guaranteed fresh OS or CDN cache"};
 try{await context.route("**/*",async route=>{const req=route.request(),url=new URL(req.url()),headers={"access-control-allow-origin":new URL(base).origin,"access-control-allow-methods":"GET, POST, OPTIONS","access-control-allow-headers":"content-type,accept"};
  if(req.method()==="OPTIONS")return route.fulfill({status:204,headers});
  if(url.pathname==="/api/health")return route.fulfill({headers,json:{status:"synthetic"}});
  if(url.pathname==="/api/tools/execute")return route.fulfill({headers,json:{data:{entities:[]}}});
  if(url.origin===new URL(base).origin)return route.continue();
  if(["cdn.jsdelivr.net","tessdata.projectnaptha.com","raw.githubusercontent.com"].includes(url.hostname)&&req.method()==="GET"){downloads.push({url:url.origin+url.pathname});return route.continue();}
  failures.push({blocked:url.origin+url.pathname});return route.abort();});
 page.on("requestfailed",req=>failures.push({url:new URL(req.url()).origin+new URL(req.url()).pathname,error:req.failure()?.errorText}));
 await page.goto(base);await page.getByRole("button",{name:"从药盒或报告识别文字"}).click();const dialog=page.getByRole("dialog",{name:"药盒 / 报告文字识别"});
 const bytes=await page.evaluate(()=>{const canvas=document.createElement("canvas");canvas.width=900;canvas.height=180;const ctx=canvas.getContext("2d");ctx.fillStyle="white";ctx.fillRect(0,0,900,180);ctx.font="42px Arial";ctx.fillStyle="black";ctx.fillText("MEDQA SYNTHETIC CHECK 2468",30,100);return canvas.toDataURL().split(",")[1];});
 await dialog.locator("input[type=file]").setInputFiles({name:"synthetic-ocr.png",mimeType:"image/png",buffer:Buffer.from(bytes,"base64")});await dialog.getByRole("radio",{name:"本地识别",exact:true}).click();
 const started=Date.now();await dialog.getByRole("button",{name:"本地识别文字",exact:true}).click();
 try{await page.waitForFunction(()=>{const el=document.querySelector("#ocr-text");return el&&el.value.trim();},{},{timeout:45000});report.state="completed";report.text=await dialog.getByRole("textbox",{name:"识别文字",exact:true}).inputValue();report.has_test_token=report.text.includes("2468");}
 catch{report.state="not_completed_within_bound";report.visible_error=await dialog.getByRole("alert").allTextContents();}
 report.elapsed_ms=Date.now()-started;
 }finally{await context.close();await browser.close();fs.writeFileSync(output,JSON.stringify(report,null,2));}console.log(JSON.stringify({state:report.state,elapsed_ms:report.elapsed_ms,downloads:downloads.length,failures:failures.length}));}
main().catch(e=>{console.error(e);process.exitCode=1;});
