// Windows HOME integration. Only a NEW isolated profile. No edits to the package.
// Arguments: distribution, new evidence directory, trusted Colibri root, models root,
// test Python, optionally a prepared model directory and the matching engine executable.
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import net from "node:net";
import crypto from "node:crypto";
import {spawn,spawnSync} from "node:child_process";
import {fileURLToPath} from "node:url";
import {setTimeout as delay} from "node:timers/promises";
const [dist,out,engine,models,python,doctorModel,doctorEngine]=process.argv.slice(2).map(x=>path.resolve(x));
assert.ok([7,9].includes(process.argv.length));
fs.mkdirSync(out);
const profile=path.join(out,"profile"),root=path.join(profile,"manager-core-v1");
for(const dir of [profile,"tmp","roaming","local"])fs.mkdirSync(path.resolve(out,dir));
const exe=path.join(dist,"NeuropolisManager.exe");
const env={...process.env,NEUROPOLIS_DEV_PROFILE:profile,APPDATA:path.join(out,"roaming"),
  LOCALAPPDATA:path.join(out,"local"),TEMP:path.join(out,"tmp"),TMP:path.join(out,"tmp")};
for(const key of Object.keys(env))if(/^path$|^python(home|path)$|^node_options$|^electron_run_as_node$/i.test(key))delete env[key];
env.Path=process.env.SystemRoot+"\\System32";
const token=crypto.randomBytes(40).toString("hex");
const hash=x=>crypto.createHash("sha256").update(x).digest("hex");
const read=name=>JSON.parse(fs.readFileSync(path.join(root,name),"utf8"));
const results=[];
function pass(id,detail={}){
  results.push({id,status:"PASS",...detail});console.log(JSON.stringify(results.at(-1)));
}
async function until(fn,label,ms=35000){
  const end=Date.now()+ms;
  while(Date.now()<end){const value=await fn();if(value)return value;await delay(100);}
  throw Error("Deadline "+label);
}
async function listen(){
  const s=net.createServer();await new Promise((ok,no)=>s.once("error",no).listen(0,"127.0.0.1",ok));return s;
}
async function free(){const s=await listen(),p=s.address().port;await new Promise(r=>s.close(r));return p;}
let app,ws,serial=0,held,failed=false;
const pending=new Map();
function call(method,params={}){
  return new Promise((resolve,reject)=>{
    const id=++serial,timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP "+method));},12000);
    pending.set(id,m=>{clearTimeout(timer);m.error?reject(Error("CDP rejected "+method)):resolve(m.result);});
    ws.send(JSON.stringify({id,method,params}));
  });
}
async function js(expression){
  const r=await call("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if(r.exceptionDetails)throw Error("Renderer evaluation failed");
  return r.result.value;
}
const el=id=>"document.getElementById("+JSON.stringify(id)+")";
const val=id=>js(el(id)+".value");
const text=id=>js(el(id)+".textContent");
async function set(id,value){await js(el(id)+".value="+JSON.stringify(value)+";"+el(id)+".dispatchEvent(new Event('input',{bubbles:true}))");}
async function click(id){
  assert.ok(await js("!"+el(id)+".disabled"),id+" disabled");
  await js(el(id)+".click()");
}
async function snap(name){
  const {data}=await call("Page.captureScreenshot",{format:"png"});
  fs.writeFileSync(path.join(out,name+".png"),Buffer.from(data,"base64"));
}
async function open(){
  const debug=await free();
  app=spawn(exe,["--user-data-dir="+profile,"--remote-debugging-address=127.0.0.1","--remote-debugging-port="+debug],
    {cwd:dist,env,stdio:"ignore",windowsHide:false});
  const tab=await until(async()=>{
    assert.equal(app.exitCode,null,"app exited");
    try{return (await (await fetch("http://127.0.0.1:"+debug+"/json/list")).json()).find(x=>x.type==="page"&&x.url.endsWith("/ui/index.html"));}
    catch{return null;}
  },"packaged window");
  ws=new WebSocket(tab.webSocketDebuggerUrl);
  ws.onmessage=e=>{const m=JSON.parse(e.data);if(pending.has(m.id)){pending.get(m.id)(m);pending.delete(m.id);}};
  await new Promise((ok,no)=>{ws.onopen=ok;ws.onerror=no;});
  await until(()=>js("document.getElementById('core-refresh')?.disabled===false"),"worker ready");
}
async function close(){
  if(!app||app.exitCode!==null)return;
  if(ws?.readyState===1){
    // Same user-visible Ctrl+Q as the Overview explains. A plain close hides.
    await call("Input.dispatchKeyEvent",{type:"rawKeyDown",modifiers:2,code:"KeyQ",
      key:"q",windowsVirtualKeyCode:81,nativeVirtualKeyCode:81});
  }
  await until(()=>app.exitCode!==null,"explicit shell exit",10000);
  assert.equal(app.exitCode,0);ws?.close();
}
async function checkTray(first){
  const pid=app.pid;
  await click("nav-settings");
  const field="setup-display_name",before=await val(field),draft="Несохранённое имя";
  await set(field,draft);
  function native(action){
    const r=spawnSync(python,["-I","-B",fileURLToPath(new URL("./tray_windows.py",import.meta.url)),
      "--integration",String(pid),dist,action],{env,encoding:"utf8",timeout:45000,windowsHide:true});
    assert.equal(r.status,0,"Native "+action+" failed: "+r.stderr.split("\n").slice(-2).join(""));
    return JSON.parse(r.stdout);
  }
  const hidden=native("hide");
  assert.equal(app.exitCode,null);
  assert.equal(read("owner.json").identity.pid,first.identity.pid);
  client("Испытательный узел");
  const shown=native("restore");
  assert.equal(hidden.hwnd,shown.hwnd);assert.equal(hidden.host,shown.host);
  await until(()=>js("!document.hidden && document.hasFocus()"),"focus restored");
  assert.equal(await val(field),draft);
  const writer=spawnSync(path.join(process.env.SystemRoot,"System32/WindowsPowerShell/v1.0/powershell.exe"),
    ["-NoProfile","-NonInteractive","-ExecutionPolicy","RemoteSigned","-File",
      path.join(dist,"Create-DesktopShortcut.ps1"),"-DestinationDirectory",out],
    {env,encoding:"utf8",timeout:30000,windowsHide:true});
  assert.equal(writer.status,0,"Private Shell link creation");
  assert.equal(native("hide").hwnd,hidden.hwnd);
  const link=native("link");
  assert.equal(link.hwnd,hidden.hwnd);assert.equal(link.host,hidden.host);
  await until(()=>js("!document.hidden && document.hasFocus()"),"shortcut focus");
  assert.equal(app.pid,pid);assert.equal(app.exitCode,null);
  assert.ok(await js("!document.getElementById('page-settings').hidden"));
  assert.equal(await val(field),draft);
  assert.equal(read("owner.json").instance,first.instance);
  await set(field,before);
  pass("MGUI-TRAY-CORE",{shellPid:pid,corePid:first.identity.pid,hidden,shown,link,sameRenderer:true,
    preservedUnsavedInput:true,clientWhileHidden:true});
}
async function online(){
  await until(async()=>await text("manager-status")==="ONLINE"&&await js("!"+el("core-stop")+".disabled"),"authenticated snapshot");
  const owner=read("owner.json");
  assert.ok((await text("core-state")).includes(String(owner.identity.pid)));
  assert.match(await text("observed-slots"),/alpha/);
  assert.match(await text("observed-slots"),/beta/);
  assert.ok(!JSON.stringify(await js("window.managerObservation.read()")).includes(fs.readFileSync(path.join(root,"viewer.key"),"ascii")));
  return owner;
}
function client(name){
  const r=spawnSync(python,["-B",fileURLToPath(new URL("./client-live.py",import.meta.url)),profile,name],
    {env,input:token,encoding:"utf8",timeout:20000,windowsHide:true});
  assert.equal(r.status,0,"Client "+(r.stderr||"").split("\n").slice(-2).join(" "));
  pass("existing-client",JSON.parse(r.stdout));
}
async function finishForm(){await until(()=>js("!"+el("core-save")+".disabled"),"wizard completion",100000);}
try{
  await open();await click("nav-settings");
  assert.equal(await val("setup-manager_id"),"");assert.ok(!fs.existsSync(path.join(root,"manager.json")));
  pass("empty-profile-no-import");
  held=await listen();
  const port=held.address().port;
  for(const [id,value] of Object.entries({"setup-manager_id":"home-qa","setup-display_name":"Испытательный узел",
    "setup-colibri_root":engine,"setup-models_root":models,listen_port:port,
    slots:"alpha "+await free()+"\nbeta "+await free()+" *",client_id:"qa-reader",client_digest:hash(token)}))await set(id,value);
  await click("core-check");await finishForm();
  assert.match(await text("setup-proof"),/порт HTTPS занят/);
  assert.ok(!fs.existsSync(path.join(root,"manager.json")));pass("foreign-port-no-write");
  await new Promise(r=>held.close(r));held=null;
  if(doctorModel){
    await set("doctor_model",doctorModel);await set("doctor_engine",doctorEngine);
  }
  await click("core-check");await finishForm();
  assert.match(await text("setup-proof"),/2\.1\.0/);
  if(doctorModel){
    const proof=await text("setup-proof");
    assert.match(proof,/engine.binary pass/);assert.match(proof,/model.shards pass/);
    pass("real-doctor",{summary:proof.split("Colibri doctor").at(-1)});
  }
  assert.ok(!fs.existsSync(path.join(root,"manager.json")));pass("engine-and-catalog-check-only");
  await click("core-save");await finishForm();
  assert.match(await text("setup-proof"),/TLS проверен/);
  await js("document.getElementById('setup-proof').scrollIntoView({block:'end'})");
  await snap("settings");
  pass("canonical-save-tls", {port,slots:read("manager.json").slots.length});
  await click("nav-overview");await click("core-start");
  const first=await online();client("Испытательный узел");
  await checkTray(first);await click("nav-overview");
  if(process.env.MGUI_TELEMETRY_SOAK==="1"){
    const costs=[], stamps=new Set();
    const script=fileURLToPath(new URL("./observe-cost.ps1",import.meta.url));
    const ps=path.join(process.env.SystemRoot,"System32/WindowsPowerShell/v1.0/powershell.exe");
    await until(async()=> (await text("metric-cpu-note")).includes("ядер") &&
      (await text("observed-gpus")).includes("WDDM"),"native hardware");
    const start=Date.now();
    for(let i=0;i<60;i++){
      if(i%10===0||i===59){
        const measurement=spawnSync(ps,["-NoProfile","-NonInteractive","-File",script,
          "-WindowPid",String(app.pid),"-CorePid",String(first.identity.pid)],{encoding:"utf8",windowsHide:true});
        assert.equal(measurement.status,0);
        costs.push(JSON.parse(measurement.stdout));
      }
      assert.equal(await text("manager-status"),"ONLINE");
      stamps.add(await text("manager-detail"));
      await delay(2000);
    }
    const before=costs[0],last=costs.at(-1),summary={};
    for(const [role,id] of [["window",app.pid],["core",first.identity.pid]]){
      const samples=costs.map(c=>c.processes.find(p=>p.pid===id));
      assert.ok(samples.every(Boolean));
      summary[role]={cpu_one_core_pct:100*(samples.at(-1).cpu_s-samples[0].cpu_s)/((last.utc-before.utc)/1000),
        working_set_first:samples[0].working_set,working_set_last:samples.at(-1).working_set,
        private_first:samples[0].private_bytes,private_last:samples.at(-1).private_bytes};
    }
    const counts=costs.map(c=>c.processes.length);
    assert.ok(stamps.size>=10);
    assert.ok(costs.every(c=>c.processes.every(p=>!p.window||!/^(cmd|powershell|pwsh|python|conhost)$/i.test(p.name))));
    fs.writeFileSync(path.join(out,"soak.json"),JSON.stringify({costs,counts,summary},null,2));
    pass("hardware-soak",{seconds:(Date.now()-start)/1000,updates:stamps.size,counts,summary});
    await snap("hardware");
  }
  const keyFile=path.join(root,"viewer.key"),original=fs.readFileSync(keyFile);
  try{
    fs.writeFileSync(keyFile,crypto.randomBytes(40).toString("hex"));
    await until(async()=>await text("manager-status")!=="ONLINE"&&
      (await text("core-state")).includes("unauthorized"),"revocation clears stale UI");
    assert.ok(await js(el("observation-details")+".hidden"));
    assert.equal(await js(el("core-stop")+".disabled"),false);
    assert.equal(await js("document.querySelectorAll('.inventory').length"),0);
    client("Испытательный узел");
  }finally{fs.writeFileSync(keyFile,original);}
  assert.equal((await online()).instance,first.instance);
  pass("invalid-desktop-credential-clears-and-recovers-without-restart");
  assert.equal((await js("window.managerCore.command({op:'status'})")).error,"worker_failure");
  assert.equal((await js("window.managerCore.command({op:'stop',pid:1})")).error,"protocol");
  pass("private-transport-and-arbitrary-pid-not-exposed");
  await snap("overview");await click("nav-models");
  assert.ok(await js("document.querySelectorAll('.inventory').length>0"));await snap("models");
  pass("real-start-render",{pid:first.identity.pid});
  const readState=()=>js("window.managerCore.command({op:'read'})");
  const stale=await readState();
  const mutation=(op,s)=>js("window.managerCore.command("+JSON.stringify({op,revision:s.revision,instance:s.instance})+")");
  assert.equal((await mutation("start",stale)).error,"wrong_state");pass("duplicate-start-denied");
  const oldShell=app.pid;
  await close();client("Испытательный узел");await open();
  const reconnected=await online();
  assert.equal(reconnected.instance,first.instance);
  assert.equal(reconnected.identity.pid,first.identity.pid);
  pass("tray-reconnect",{oldShell,newShell:app.pid,sameCorePid:reconnected.identity.pid});
  await click("nav-settings");
  assert.equal(await val("setup-colibri_root"),engine);assert.equal(await val("setup-models_root"),models);
  assert.equal(await val("listen_port"),String(port));pass("window-independent-and-settings-reopened");
  if(doctorModel)assert.equal(await val("doctor_model"),doctorModel);
  await set("setup-display_name","Узел после перезапуска");
  await click("core-save");await finishForm();assert.equal((await readState()).pending,true);
  client("Испытательный узел");pass("pending-does-not-disturb-current");
  await click("nav-overview");await click("core-restart");
  await until(async()=>{try{return read("owner.json").instance!==first.instance;}catch{return false;}},"new instance");
  const second=await online();assert.notEqual(second.identity.pid,first.identity.pid);
  assert.equal((await mutation("stop",stale)).error,"profile_changed");
  client("Узел после перезапуска");pass("restart-new-identity-stale-stop-denied",{pid:second.identity.pid});
  await click("core-stop");await until(()=>js("!"+el("core-start")+".disabled"),"stopped");
  assert.equal((await readState()).state,"stopped");
  assert.equal(await js("document.querySelectorAll('.inventory').length"),0);
  assert.throws(()=>process.kill(second.identity.pid,0));
  const check=net.createServer();await new Promise((ok,no)=>check.once("error",no).listen(port,"127.0.0.1",ok));check.close();
  pass("graceful-stop-port-released");await close();
}catch(error){
  failed=true;console.error(error.message);
  if(ws?.readyState===1)for(const id of ["core-state","core-feedback","setup-proof"]){
    const value=await text(id).catch(()=>"");console.error(id,value.replace(/[a-f0-9]{64}/g,"[digest]"));
  }
}finally{
  held?.close();
  try{await close();}catch{failed=true;if(app?.exitCode===null)app.kill();}
  // Recovery is scoped to this brand-new profile and still uses normal ownership checks.
  const worker=spawnSync(path.join(dist,"resources/python/python.exe"),["-I","-B",
    path.join(dist,"resources/python/core/desktop_host.py"),profile,"worker"],
    {env,input:'{"v":1,"op":"read"}\n',encoding:"utf8",windowsHide:true});
  if(worker.status===0){
    const s=JSON.parse(worker.stdout);
    if(s.state==="running"){
      failed=true;
      const clean=spawnSync(path.join(dist,"resources/python/python.exe"),["-I","-B",
        path.join(dist,"resources/python/core/desktop_host.py"),profile,"worker"],{env,windowsHide:true,encoding:"utf8",
        input:JSON.stringify({v:1,op:"stop",revision:s.revision,instance:s.instance})+"\n"});
      console.log("recovery stop",clean.status===0&&JSON.parse(clean.stdout).state==="stopped");
    }else if(s.state!=="stopped")failed=true;
  }else failed=true;
  fs.writeFileSync(path.join(out,"results.json"),JSON.stringify({status:failed?"FAIL":"PASS",results},null,2));
  process.exitCode=failed?1:0;
}
