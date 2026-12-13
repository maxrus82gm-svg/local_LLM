"use strict";
// Copied only into the isolated QA fixture; never shipped.
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const {app,Menu,nativeImage,shell}=require("electron");
const {createWindow}=require("./window.cjs");
const {createDraftStore}=require("./setup-draft.cjs");
const out=process.env.NEUROPOLIS_MGUI_QA_DIR;
if(!out||!path.isAbsolute(out))throw new Error("Missing isolated QA output directory");
const profile=path.join(out,"electron-test-profile");
fs.mkdirSync(profile,{recursive:true});
app.setPath("userData",profile);
app.setPath("sessionData",profile);
app.disableHardwareAcceleration();
app.commandLine.appendSwitch("disable-background-networking");
const results=[];
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
let win;
let observationFixture=null;
let localReads=0;
const folderAnswers=[];
const folderCalls=[];
const stages=[];
function progress(active,phase){
  if(phase)stages.push({phase,utc:new Date().toISOString()});
  fs.writeFileSync(path.join(out,"ui-progress.json"),JSON.stringify({
    pid:process.pid,active,stages,completed:results.map(r=>r.id),
    visible:win?.isVisible(),minimized:win?.isMinimized()
  }));
}
async function check(id,fn){
  // Preserve the last stage even if Electron hangs before the final gate.
  progress(id);
  const started=Date.now();
  try{const detail=await fn();results.push({id,status:"PASS",ms:Date.now()-started,detail});}
  catch(error){results.push({id,status:"FAIL",ms:Date.now()-started,error:String(error.message)});throw error;}
}
const js=code=>win.webContents.executeJavaScript(typeof code==="function"?"("+code.toString()+")()":code);
async function click(selector){
  await js("document.querySelector("+JSON.stringify(selector)+").click()");
  await wait(35);
}
// Runs in the renderer. The old zoom can also look narrow and collapsed.
async function exerciseCompactMenu(targetWidth){
  const narrow=matchMedia("(max-width:760px)");
  const toggle=document.getElementById("toggle-nav");
  const shell=document.getElementById("shell");
  const models=document.getElementById("nav-models");
  const atTarget=()=>narrow.matches && innerWidth===targetWidth;
  const menuIs=open=>toggle.getAttribute("aria-expanded")===String(open) &&
    shell.classList.contains("collapsed")===!open;
  const start=performance.now();
  let stableFrames=0;
  let frame, timer;
  let opened;
  const reset=()=>{stableFrames=0;};
  function nextFrame(){
    return new Promise(resolve=>{frame=requestAnimationFrame(resolve);});
  }
  let closedEarly=false;
  const changes=new MutationObserver(records=>{
    // A false old value catches even a close/reopen within a single frame.
    if(!menuIs(true) || records.some(r=>r.oldValue==="false"))closedEarly=true;
  });
  const timeoutMessage="Compact layout did not settle within 1000 ms";
  const deadline=new Promise((_,reject)=>{
    timer=setTimeout(()=>reject(Error(opened===undefined ? timeoutMessage :
      "Compact menu did not finish its stability check within 1000 ms")),1000);
  });
  window.addEventListener("resize",reset);
  narrow.addEventListener("change",reset);
  try{
    // Resize and media callbacks can still be queued after the DOM first matches.
    while(stableFrames<2){
      await Promise.race([nextFrame(),deadline]);
      if(performance.now()-start>=1000)throw Error(timeoutMessage);
      stableFrames=atTarget() && menuIs(false) ? stableFrames+1 : 0;
    }
    const ready={width:innerWidth,readyMs:performance.now()-start,stableFrames};
    toggle.click();
    if(!menuIs(true))throw Error("Compact menu did not open on one click");
    changes.observe(toggle,{attributeFilter:["aria-expanded"],attributeOldValue:true});
    opened=performance.now();
    // Keep at least the original 35 ms observation interval. Fail on the
    // first lost opening rather than waiting for the menu to become open again.
    let openFrames=0;
    do{
      await Promise.race([nextFrame(),deadline]);
      if(closedEarly || !atTarget() || !menuIs(true)){
        throw Error("Compact menu closed before Models navigation");
      }
      openFrames++;
    }while(openFrames<2 || performance.now()-opened<35);
    const openMs=performance.now()-opened;
    models.click();
    if(!menuIs(false) || document.getElementById("page-models").hidden ||
        models.getAttribute("aria-current")!=="page"){
      throw Error("Models navigation did not close the compact menu");
    }
    return {...ready,openMs,openFrames};
  }finally{
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    window.removeEventListener("resize",reset);
    narrow.removeEventListener("change",reset);
    changes.disconnect();
  }
}
async function screenshot(name){
  const image=await win.webContents.capturePage();
  assert.ok(!image.isEmpty(),"Empty screenshot");
  const bitmap=image.toBitmap(),colors=new Set();
  for(let i=0;i+4<=bitmap.length;i+=4*97)colors.add(bitmap.readUInt32LE(i));
  assert.ok(colors.size>20,"Screenshot lacks rendered UI");
  fs.writeFileSync(path.join(out,name),image.toPNG());
  return {size:image.getSize(),sampledColors:colors.size};
}
async function run(){
  progress("app-ready","main");
  await app.whenReady();
  progress("create-window","electron-ready");
  Menu.setApplicationMenu(null);
  // Reject invalid or ambiguous main-only provisioning before creating a window.
  await assert.rejects(createWindow({managerProfile:{}}),/invalid_profile/);
  await assert.rejects(createWindow({managerProfile:{},managerReader:async()=>null}),/Ambiguous observation source/);
  win=await createWindow({
    localReader:async()=>{localReads++;return {cpu:{logical:12,model:"Synthetic CPU",utilization:25},ram:{total:64,free:40}};},
    managerReader:async()=>observationFixture,
    setupStore:createDraftStore(profile),
    folderPicker:async(owner,kind)=>{
      assert.equal(owner,win);folderCalls.push(kind);
      assert.ok(folderAnswers.length,"Unexpected folder chooser");return folderAnswers.shift();
    }
  });
  progress("native-shell","window");
  await wait(200);
  await check("MGUI-NATIVE-SHELL",async()=>{
    assert.ok(win.isVisible()&&win.isResizable()&&win.isMaximizable()&&win.isMinimizable());
    assert.match(win.getTitle(),/Нейрополис/);
    const icon=nativeImage.createFromPath(path.join(__dirname,"neuropolis.ico"));
    assert.ok(!icon.isEmpty(),"Custom icon failed to load");
    return {electron:process.versions.electron,platform:process.platform,arch:process.arch,bounds:win.getBounds(),icon:icon.getSize()};
  });
  await check("MGUI-NORMAL-FAIL-CLOSED",async()=>{
    const r=await js(()=>({
      status:document.getElementById("shell-status").textContent,
      manager:document.getElementById("manager-status").textContent,
      metrics:[...document.querySelectorAll(".metric strong")].map(e=>e.textContent),
      banner:document.getElementById("preview-banner").hidden,
      models:document.querySelectorAll(".model-row").length,
      operations:[...document.querySelectorAll("[data-operation]")].map(e=>e.disabled)
    }));
    assert.equal(r.status,"НЕ ПРОВЕРЕНО");
    assert.equal(r.manager,"НЕИЗВЕСТНО");
    assert.deepEqual(r.metrics,["—","—","—","—"]);
    assert.equal(r.banner,true);assert.equal(r.models,0);
    assert.ok(r.operations.length>=10&&r.operations.every(Boolean));
    return {disabledOperations:r.operations.length};
  });
  await check("MGUI-SECURITY-NEGATIVE",async()=>{
    const prefs=win.webContents.getLastWebPreferences();
    assert.equal(prefs.nodeIntegration,false);
    assert.equal(prefs.contextIsolation,true);
    assert.equal(prefs.sandbox,true);
    assert.equal(prefs.webSecurity,true);
    const r=await js(async()=>({
      require:typeof require,process:typeof process,
      popup:window.open("https://example.invalid")===null,
      fetchDenied:await fetch("https://example.invalid").then(()=>false,()=>true),
      csp:document.querySelector("meta[http-equiv='Content-Security-Policy']").content
    }));
    assert.equal(r.require,"undefined");assert.equal(r.process,"undefined");
    assert.equal(r.popup,true);assert.equal(r.fetchDenied,true);
    assert.match(r.csp,/connect-src 'none'/);
    const original=win.webContents.getURL();
    await js("location.href='https://example.invalid'; true");
    await wait(200);
    assert.equal(win.webContents.getURL(),original);
    assert.equal(await js("document.getElementById('shell-status').textContent"),"НЕ ПРОВЕРЕНО");
    return {rendererNode:false,remoteNavigation:"denied",popup:"denied",network:"denied"};
  });
  await check("MGUI-NAVIGATION",async()=>{
    for(const page of ["models","clients","events","settings","overview"]){
      await click("#nav-"+page);
      const state=await js(()=>({
        visible:[...document.querySelectorAll(".page")].filter(e=>!e.hidden).map(e=>e.id),
        selected:[...document.querySelectorAll("[aria-current=page]")].map(e=>e.id)
      }));
      assert.deepEqual(state.visible,["page-"+page]);
      assert.deepEqual(state.selected,["nav-"+page]);
    }
    await click("#open-models");
    assert.equal(await js("document.getElementById('page-models').hidden"),false);
    return {pages:5};
  });
  await check("MGUI-PREVIEW-ISOLATION",async()=>{
    await click("#preview-toggle");
    assert.equal(await js("document.getElementById('preview-banner').hidden"),false);
    assert.equal(await js("document.querySelectorAll('.model-row').length"),3);
    await click("[data-model=kat]");
    assert.match(await js("document.getElementById('selected-name').textContent"),/KAT-Coder/);
    assert.equal(await js("document.getElementById('field-context').value"),"16384");
    await click("#mode-cuda");
    assert.equal(await js("document.getElementById('field-context').value"),"32768");
    assert.equal(await js("document.getElementById('field-preset').value"),"CUDA · пример");
    assert.equal(await js("[...document.querySelectorAll('[data-operation]')].every(e=>e.disabled)"),true);
    await click("#preview-toggle");
    assert.equal(await js("document.querySelectorAll('.model-row').length"),0);
    assert.equal(await js("document.getElementById('field-context').value"),"—");
    assert.equal(await js("document.getElementById('mode-cuda').disabled"),true);
    assert.equal(await js("document.getElementById('preview-banner').hidden"),true);
    return {sampleSelection:"PASS",sampleModes:"PASS",noPersistentData:true};
  });
  await check("MGUI-RESIZE-AND-ZOOM",async()=>{
    const measurements=[];
    win.setContentSize(1120,700);await wait(150);
    const before=await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')");
    await click("#toggle-nav");
    assert.notEqual(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),before);
    await click("#toggle-nav");
    await click("#preview-toggle");
    for(const [width,height,zoom] of [[1120,700,1],[840,580,1],[720,480,1],[840,580,1.5],[800,540,2]]){
      win.setContentSize(width,height);
      win.webContents.setZoomFactor(zoom);
      await wait(140);
      const m=await js(()=>{
        const w=document.getElementById("workspace"),content=document.getElementById("content"),bounds=w.getBoundingClientRect();
        const over=[...content.querySelectorAll("button,input,.card,.metric")].filter(e=>{
          const r=e.getBoundingClientRect();
          return r.width>0&&r.height>0&&(r.left<bounds.left-2||r.right>bounds.right+2);
        }).map(e=>e.id||e.className||e.tagName);
        return {viewport:[innerWidth,innerHeight],workspace:[w.clientWidth,w.scrollWidth],content:[content.clientWidth,content.scrollWidth],over};
      });
      assert.ok(m.workspace[1]<=m.workspace[0]+2,JSON.stringify(m));
      assert.ok(m.content[1]<=m.content[0]+2,JSON.stringify(m));
      assert.deepEqual(m.over,[],JSON.stringify(m));
      measurements.push({requested:[width,height],zoom,...m});
    }
    if(win.isMinimized())win.restore();
    await click("#nav-overview");
    assert.equal(await js("document.getElementById('page-models').hidden"),true);
    const compactWidth=720;
    win.webContents.setZoomFactor(1);
    win.setContentSize(compactWidth,520);
    const navigation=await js("("+exerciseCompactMenu.toString()+")("+compactWidth+")");
    await wait(35);
    assert.equal(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),"false");
    assert.equal(await js("document.getElementById('page-models').hidden"),false);
    win.setContentSize(800,560);await wait(180);
    const compact=await screenshot("desktop-compact.png");
    win.setContentSize(1320,800);await wait(180);
    const wide=await screenshot("desktop-models.png");
    await click("#nav-overview");
    const overview=await screenshot("desktop-overview.png");
    return {measurements,navigation,compact,wide,overview,physicalDpi:"NOT RUN — Chromium zoom simulation"};
  });
  await check("MGUI-OBSERVATION-READ-ONLY",async()=>{
    const waitFor=async expression=>{
      for(let i=0;i<100;i++){if(await js(expression))return;await wait(50);}
      throw Error("Observation DOM deadline: "+expression);
    };
    // Previous layout test intentionally leaves preview active.
    await click("#preview-toggle");
    await click("#nav-overview");
    assert.equal(localReads,0,"No hardware probe without explicit observation");
    await click("#observe-toggle");
    await waitFor('document.getElementById("metric-cpu").textContent==="25%"');
    assert.equal(await js('document.getElementById("metric-ram").textContent'),"24 / 64 GiB");
    assert.equal(await js('document.getElementById("manager-status").textContent'),"НЕИЗВЕСТНО");
    assert.equal(await js('document.getElementById("metric-vram").textContent'),"—");
    assert.equal(await js('document.getElementById("metric-models").textContent'),"—");
    assert.deepEqual(await js('Object.keys(window.managerObservation)'),["read"]);
    assert.equal(await js('typeof window.managerObservation.send'),"undefined");
    const now=new Date().toISOString();
    observationFixture={identity:{manager_id:"m1",client_id:"c1"},snapshot:{
      schema:"ultra.manager.live.v1",source:"LIVE_HOST",manager_id:"m1",viewer_id:"c1",
      display_name:"Synthetic Manager",generated_at_utc:now,admission_enabled:false,reservation_granted:false,
      memory:{state:"live",total_gib:64,free_gib:40},
      slots:[
        {slot_id:"s1",instance_id:"instance1",engine_state:"ready",availability:"busy",context_tokens:65536},
        {slot_id:"denied",instance_id:"private",engine_state:"ready",availability:"denied"}
      ],
      control:{manager_id:"m1",slots:[{slot_id:"s1",authorized:true},{slot_id:"denied",authorized:false}],
        instances:[{slot_id:"s1",instance_id:"instance1",released:false,model_id:"test-model",mode:"cuda",state:"READY"},
          {slot_id:"denied",instance_id:"private",released:false,model_id:"DO-NOT-DISPLAY",mode:"cpu",state:"READY"}],
        gpu:{age_seconds:0,devices:[{uuid:"GPU-1",name:"Synthetic GPU A",total_gib:16,used_gib:4},
          {uuid:"GPU-2",name:"Synthetic GPU B",total_gib:8,used_gib:2}]}}
    }};
    await waitFor('document.getElementById("manager-status").textContent==="ONLINE"');
    assert.equal(await js('document.getElementById("metric-vram").textContent'),"6 / 24 GiB");
    assert.equal(await js('document.getElementById("metric-models").textContent'),"1 / 1");
    assert.equal(await js('document.getElementById("observed-slots").textContent'),
      "s1 · BUSY · test-model · CUDA · 65536 ток.");
    assert.ok(!(await js('document.getElementById("observed-slots").textContent')).includes("DO-NOT-DISPLAY"));
    assert.equal(await js('document.querySelectorAll("#observed-gpus li").length'),2);
    assert.equal(await js('[...document.querySelectorAll("[data-operation]")].every(e=>e.disabled)'),true);
    const screenshotResult=await screenshot("desktop-observation-synthetic.png");
    // A changed identity invalidates the entire prior manager view on the next poll.
    observationFixture.identity.client_id="other";
    await waitFor('document.getElementById("manager-status").textContent==="НЕИЗВЕСТНО"');
    assert.equal(await js('document.getElementById("metric-vram").textContent'),"—");
    assert.equal(await js('document.getElementById("observation-details").hidden'),true);
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("observe-toggle").disabled'),true);
    assert.equal(await js('document.getElementById("metric-cpu").textContent'),"22%");
    const reads=localReads;
    await wait(3200);
    assert.equal(localReads,reads,"Preview must stop observation polling");
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("metric-cpu").textContent'),"—");
    assert.equal(await js('document.getElementById("observe-toggle").getAttribute("aria-pressed")'),"false");
    return {synthetic:true,localReads,identityMismatch:"cleared",deniedSlot:"not exposed",preview:"isolated",screenshot:screenshotResult};
  });
  await check("MGUI-SETUP-DRAFT-IPC",async()=>{
    await click("#nav-settings");
    const keys=["manager_id","display_name","colibri_root","models_root"];
    assert.deepEqual(await js('Object.keys(window.managerSetup)'),["read","save","pickFolder"]);
    assert.deepEqual(await js('window.managerSetup.read()'),{state:"unconfigured",draft:null});
    assert.equal(await js('document.getElementById("save-setup").disabled'),false);
    assert.deepEqual(await js('Array.from(document.querySelectorAll("#setup-fields input"),e=>e.value)'),["","","",""]);
    const fixture={manager_id:"ui-test",display_name:"Тестовый Manager",colibri_root:"C:\\synthetic\\Colibri",models_root:"D:\\synthetic\\models"};
    const rejected=await js("window.managerSetup.save("+JSON.stringify({...fixture,token:"forbidden"})+")");
    assert.equal(rejected.reason,"invalid_fields");
    assert.deepEqual(await js('window.managerSetup.read()'),{state:"unconfigured",draft:null});
    for(const key of keys)await js("document.getElementById("+JSON.stringify("setup-"+key)+").value="+JSON.stringify(fixture[key]));
    await click("#save-setup");
    for(let i=0;i<100;i++){
      if((await js('window.managerSetup.read()')).state==="draft")break;
      await wait(50);
    }
    assert.deepEqual(await js('window.managerSetup.read()'),{state:"draft",draft:fixture});
    assert.deepEqual(createDraftStore(profile).read(),{state:"draft",draft:fixture});
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("save-setup").disabled'),true);
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("manager-status").textContent'),"НЕИЗВЕСТНО");
    assert.equal(await js('[...document.querySelectorAll("[data-operation]")].every(e=>e.disabled)'),true);
    return {profile:"isolated fixture",startup:"unconfigured",save:"draft only",credentialField:"rejected",core:"unbound"};
  });
  await check("MGUI-SETUP-FOLDER-PICKER",async()=>{
    await click("#nav-settings");
    const root=path.join(out,"folder-selection-fixture");
    const colibri=path.join(root,"Colibri с пробелами"),models=path.join(root,"Models"),missing=path.join(root,"Missing");
    fs.mkdirSync(path.join(colibri,"c"),{recursive:true});fs.mkdirSync(models);fs.mkdirSync(missing);
    for(const marker of ["c/coli","c/openai_server.py","c/version.py","ULTRA-CONTROL.py"])
      fs.writeFileSync(path.join(colibri,marker),"synthetic marker; never executed");
    const state=kind=>js("document.getElementById("+JSON.stringify("check-"+kind)+").dataset.state");
    const value=kind=>js("document.getElementById("+JSON.stringify("setup-"+kind)+").value");
    const waitState=async(kind,wanted)=>{
      for(let i=0;i<100;i++){if(await state(kind)===wanted)return;await wait(50);}
      throw Error("Folder check deadline: "+kind+" "+wanted);
    };
    assert.deepEqual(folderCalls,[]);
    const original=await js("window.managerSetup.read()");
    assert.equal(original.state,"draft");
    assert.equal(await state("colibri_root"),"unchecked");
    assert.equal(await js('window.managerSetup.pickFolder("bad").then(()=>false,()=>true)'),true);
    assert.equal(await js('window.managerSetup.pickFolder({kind:"models_root",path:"C:\\\\unsafe"}).then(()=>false,()=>true)'),true);
    assert.deepEqual(folderCalls,[]);
    folderAnswers.push({canceled:false,filePaths:[colibri]});
    await click("#pick-colibri_root");await waitState("colibri_root","colibri_layout_present");
    assert.equal(await value("colibri_root"),colibri);
    folderAnswers.push({canceled:true,filePaths:[]});
    await click("#pick-colibri_root");await waitState("colibri_root","colibri_layout_present");
    assert.equal(await value("colibri_root"),colibri);
    folderAnswers.push({canceled:false,filePaths:[missing]});
    await click("#pick-colibri_root");await waitState("colibri_root","colibri_layout_missing");
    assert.equal(await value("colibri_root"),missing);
    folderAnswers.push({canceled:false,filePaths:[models]});
    await click("#pick-models_root");await waitState("models_root","folder_accessible");
    assert.equal(await value("models_root"),models);
    assert.deepEqual(await js("window.managerSetup.read()"),original,"Picker must never auto-save");
    await js(()=>{const e=document.getElementById("setup-models_root");e.value="C:\\typed-only";e.dispatchEvent(new Event("input",{bubbles:true}));});
    assert.equal(await state("models_root"),"unchecked");
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("pick-colibri_root").disabled&&document.getElementById("pick-models_root").disabled'),true);
    await click("#pick-models_root");
    assert.deepEqual(folderCalls,["colibri_root","colibri_root","colibri_root","models_root"]);
    await click("#preview-toggle");
    assert.equal(await js('document.getElementById("manager-status").textContent'),"НЕИЗВЕСТНО");
    assert.equal(await js('[...document.querySelectorAll("[data-operation]")].every(e=>e.disabled)'),true);
    assert.equal(folderAnswers.length,0);
    return {chooser:"trusted injected native-dialog substitute",actualFilesystem:"synthetic directories and files",nativeDialogInteraction:"NOT RUN",cancel:"preserved",missingLayout:"detected",manualEdit:"unchecked",autoSave:false,core:"unbound"};
  });
  await check("MGUI-SHORTCUT-INDEPENDENT-READBACK",async()=>{
    // Read the actual .lnk through Chromium's native implementation, not
    // through the production C# writer/reader or the failing WScript layer.
    const evidence=JSON.parse(fs.readFileSync(path.join(out,"shortcut-fixtures-results.json"),"utf8").replace(/^\uFEFF/,""));
    const required=["windows-powershell","pwsh","wrong-icon","wrong-target","wrong-arguments","malformed"];
    assert.deepEqual(evidence.fixtures.map(f=>f.id).sort(),required.slice().sort());
    const samePath=(actual,expected)=>assert.equal(typeof actual==="string"?actual.toLowerCase():actual,expected.toLowerCase());
    const verified=[];
    for(const f of evidence.fixtures){
      const relative=path.relative(out,f.path);
      assert.ok(relative&&!path.isAbsolute(relative)&&relative!==".."&&!relative.startsWith(".."+path.sep),"Fixture path escape");
      assert.ok(fs.statSync(f.path).isFile(),"Missing real link: "+f.id);
      if(f.id==="malformed"){
        assert.equal(f.valid,false);
        assert.throws(()=>shell.readShortcutLink(f.path),"Malformed .lnk was accepted");
      }else{
        assert.equal(f.valid,true);
        const actual=shell.readShortcutLink(f.path);
        samePath(actual.target,f.target);
        samePath(actual.cwd,f.cwd);
        samePath(actual.icon,f.icon);
        assert.equal(actual.iconIndex,f.iconIndex,f.id+" icon index");
        assert.equal(actual.args??"",f.args,f.id+" arguments");
      }
      verified.push(f.id);
    }
    return {reader:"Electron shell.readShortcutLink",verified,legacyReadback:evidence.legacyReadback};
  });
}
run().then(()=>{
  progress(null);
  fs.writeFileSync(path.join(out,"ui-results.json"),JSON.stringify({status:"PASS",results},null,2));
  if(win&&!win.isDestroyed())win.destroy();
  app.exit(0);
}).catch(async error=>{
  try{if(win&&!win.isDestroyed())await screenshot("desktop-failure.png");}catch(_){}
  fs.writeFileSync(path.join(out,"ui-results.json"),JSON.stringify({status:"FAIL",results,error:String(error.message)},null,2));
  if(win&&!win.isDestroyed())win.destroy();
  app.exit(1);
});
