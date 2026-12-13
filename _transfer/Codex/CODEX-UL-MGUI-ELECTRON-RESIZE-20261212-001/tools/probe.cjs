"use strict";
// Task-local experiments. The lab copy has the released window, UI, CSS and preload.
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const crypto = require("node:crypto");
const {app, Menu} = require("electron");
const task = path.dirname(__dirname);
const {createWindow} = require(path.join(process.resourcesPath,"app","window.cjs"));
const mode = process.argv[1];
const label = process.argv[2];
assert.ok(["stock","proposal","candidate","interaction"].includes(mode));
assert.match(label,/^[a-zA-Z0-9_-]+$/);
const output = path.join(task,label);
fs.mkdirSync(output);
const profile = path.join(output,"profile");
fs.mkdirSync(profile);
app.setPath("userData",profile);
app.setPath("sessionData",profile);
app.disableHardwareAcceleration();
app.commandLine.appendSwitch("disable-background-networking");
const file = mode === "candidate" ? path.join(task,"../../Manager_Ultra_LLM/Desktop/qa/runner.cjs")
  : path.join(task,"inputs",mode === "proposal" ? "proposal.cjs" : "runner.cjs");
const source = fs.readFileSync(file,"utf8");
const sha256 = crypto.createHash("sha256").update(source).digest("hex");
const cases = [];
let win;
const wait = ms=>new Promise(resolve=>setTimeout(resolve,ms));
const js = code=>win.webContents.executeJavaScript(typeof code === "function" ? "("+code.toString()+")()" : code);
async function click(selector){
  await js("document.querySelector("+JSON.stringify(selector)+").click()");
  await wait(35);
}
function monitor(){
  const button = document.getElementById("toggle-nav");
  const shell = document.getElementById("shell");
  const media = matchMedia("(max-width:760px)");
  const trace = [];
  const stamp = event=>trace.push({
    event, ms:performance.now(), width:innerWidth, height:innerHeight,
    narrow:media.matches, expanded:button.getAttribute("aria-expanded"),
    collapsed:shell.classList.contains("collapsed"),
    models:!document.getElementById("page-models").hidden
  });
  window.probe={trace, stamp};
  window.addEventListener("resize",()=>stamp("resize"));
  media.addEventListener("change",()=>stamp("media-change"));
  button.addEventListener("click",()=>stamp("before-click"),true);
  button.addEventListener("click",()=>stamp("after-click"));
  document.getElementById("nav-models").addEventListener("click",()=>stamp("models-click"),true);
  new MutationObserver(()=>stamp("aria-mutation")).observe(button,{attributeFilter:["aria-expanded"]});
  stamp("initial");
}
async function prime(){
  win.webContents.setZoomFactor(1);
  win.setContentSize(1120,700);
  await new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>reject(new Error("load timeout")),5000);
    win.webContents.once("did-finish-load",()=>{clearTimeout(timer);resolve();});
    win.webContents.reloadIgnoringCache();
  });
  await js(monitor);
  await click("#nav-models");
  await click("#preview-toggle");
  for(const [w,h,z] of [[720,480,1],[840,580,1.5],[800,540,2]]){
    win.setContentSize(w,h);
    win.webContents.setZoomFactor(z);
    await wait(140);
    await js("probe.stamp('zoom-"+z+"')");
  }
  assert.equal(win.webContents.getZoomFactor(),2);
  assert.equal(await js("innerWidth"),400);
}
async function original(){
  // Run the previous runner's literal instructions, including its 35 ms click helper.
  const start=source.indexOf("if(win.isMinimized())win.restore();");
  const end=source.indexOf("win.setContentSize(800,560);",start);
  assert.ok(start>0 && end>start);
  const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor;
  return new AsyncFunction("win","js","assert","click","wait",source.slice(start,end))(win,js,assert,click,wait);
}
async function runCase(name, exercise){
  await prime();
  const row={name};
  cases.push(row);
  try{
    await js("probe.stamp('start')");
    row.detail=await exercise();
    row.observed="PASS";
  }catch(e){
    row.observed="FAIL";
    row.error=String(e.message);
  }finally{
    await js("probe.stamp('end')");
    await wait(75);
    row.trace=await js("probe.trace");
    row.toggleCount=row.trace.filter(x=>x.event==="before-click").length;
    save();
  }
  return row;
}
function save(){
  fs.writeFileSync(path.join(output,"trace.json"),JSON.stringify({mode,sha256,electron:process.versions.electron,cases},null,2));
}
async function run(){
  await app.whenReady();
  Menu.setApplicationMenu(null);
  win=await createWindow({localReader:async()=>null,managerReader:async()=>null});
  if(mode==="stock"){
    const row=await runCase("unchanged-sequence",original);
    if(row.observed!=="PASS")throw Error(row.error);
  }else if(mode==="candidate" && label==="alignedCandidate"){
    const row=await runCase("candidate-after-frame",async()=>{
      const start=source.indexOf("async function exerciseCompactMenu(");
      const end=source.indexOf("async function screenshot(",start);
      const reset=source.indexOf("    const compactWidth=720;");
      const finish=source.indexOf("    win.setContentSize(800,560);",reset);
      assert.ok(start>0&&end>start&&reset>end&&finish>reset);
      const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor;
      const play=new AsyncFunction("win","js","assert","wait",
        source.slice(start,end)+source.slice(reset,finish)+"return navigation;");
      await click("#nav-overview");
      await js(()=>new Promise(resolve=>requestAnimationFrame(()=>{
        probe.stamp("aligned");
        resolve();
      })));
      return play(win,js,assert,wait);
    });
    assert.equal(row.observed,"PASS",row.error);
    assert.equal(row.toggleCount,1);
    const last=row.trace.at(-1);
    assert.ok(last.models&&last.expanded==="false"&&last.width===720);
  }else if(mode==="interaction"){
    await require("./interaction.cjs")({win,runCase,js,click,wait,assert,original});
  }else if(mode==="proposal"){
    await runCase("two-frames-normal",original);
    const row=await runCase("two-frames-before-final-viewport",async()=>{
      // Hold the real window at zoom 2, then apply the final requests. This is
      // an injected delay, not a measured native latency.
      const delayed={
        webContents:{setZoomFactor:()=>{}},
        isMinimized:()=>false,
        setContentSize:(w,h)=>setTimeout(()=>{win.webContents.setZoomFactor(1);win.setContentSize(w,h);},180)
      };
      const start=source.indexOf("if(win.isMinimized())win.restore();");
      const end=source.indexOf("win.setContentSize(800,560);",start);
      const AsyncFunction=Object.getPrototypeOf(async()=>{}).constructor;
      await new AsyncFunction("win","js","assert","click","wait",source.slice(start,end))(delayed,js,assert,click,wait);
      await wait(230);
    });
    const first=row.trace.find(x=>x.event==="before-click");
    assert.ok(first&&first.width===400,"Did not observe early click on stale zoom");
  }else{
    await require("./candidate-cases.cjs")({win,runCase,js,click,wait,assert,source});
  }
}
function finish(code,error){
  if(error)fs.writeFileSync(path.join(output,"fault.txt"),String(error.message));
  save();
  if(win&&!win.isDestroyed())win.destroy();
  app.exit(code);
}
run().then(()=>finish(0),e=>finish(1,e));
