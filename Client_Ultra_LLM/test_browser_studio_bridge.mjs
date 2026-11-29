// Actual Windows Client source process + isolated TLS Manager and Chrome.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import readline from 'node:readline';
import {spawn, execFileSync} from 'node:child_process';
import net from 'node:net';
import {fileURLToPath} from 'node:url';
import {chromeSession, delay} from './browser_qa_helpers.mjs';

const here=path.dirname(fileURLToPath(import.meta.url));
const rootBase=process.env.UL_QA_ROOT || path.resolve(here,'../Test/ci');
await fs.mkdir(rootBase,{recursive:true});
const root=await fs.mkdtemp(path.join(rootBase,'studio-bridge-'));
const managerProfile=path.join(root,'manager-fixture');
const profile=path.join(root,'client-profile');
const fixture=spawn('py',['-3.12','-X','utf8','-B',path.join(here,'offline_stream_host.py'),managerProfile],
  {windowsHide:true,stdio:['pipe','pipe','ignore']});
const lines=readline.createInterface({input:fixture.stdout});
const fixtureExit=new Promise(resolve=>fixture.once('exit',resolve));
let browser, client, stage='fixture';
const resultDir=path.resolve(here,'../Test/ci/results');
const results={status:'NOT_RUN',scope:'Windows real source Client process; isolated TLS synthetic Manager; no production'};
const nextLine=()=>new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{lines.off('line',done);reject(Error('Manager fixture deadline'));},30000);
  function done(line){clearTimeout(timer);resolve(line);}
  lines.once('line',done);
});
// Direct interpreter, not py.exe: killing this PID really kills the
// Client process, so the crash test cannot leave a child running.
const pythonExe=execFileSync('py',['-3.12','-c','import sys; print(sys.executable)'],{encoding:'utf8',windowsHide:true}).trim();
function launch(port){
  const args=['-X','utf8','-B',path.join(here,'web_client.py'),'--config-dir',profile,'--no-browser'];
  if(port!==undefined)args.push('--port',String(port));
  const process=spawn(pythonExe,args,{windowsHide:true,stdio:'ignore'});
  return {process,exit:new Promise(resolve=>process.once('exit',resolve))};
}
async function start(expectedPort){
  client=launch(expectedPort);
  for(let i=0;i<600;i++){
    if(client.process.exitCode!==null)throw Error('Client source process exited');
    try{
      const port=Number(await fs.readFile(path.join(profile,'.web-client.port'),'ascii'));
      if(port>0&&port<=65535&&(expectedPort===undefined||port===expectedPort)){
        const url='http://127.0.0.1:'+port;
        if((await fetch(url+'/api/config',{signal:AbortSignal.timeout(2000)})).ok){
          client.url=url;return url;
        }
      }
    }catch{}
    await delay(100);
  }
  throw Error('Client start deadline');
}
async function stop(){
  if(!client)return;
  const current=client;
  try{
    if(current.url&&current.process.exitCode===null){
      const {csrf}=await(await fetch(current.url+'/api/session',{signal:AbortSignal.timeout(3000)})).json();
      const response=await fetch(current.url+'/api/shutdown',{method:'POST',headers:{Origin:current.url,'X-Ultra-CSRF':csrf},signal:AbortSignal.timeout(3000)});
      assert.equal(response.status,200);
    }
  }finally{
    const timer=setTimeout(()=>current.process.kill(),5000);
    try{assert.equal(await current.exit,0,'Client did not exit normally');}finally{clearTimeout(timer);client=null;}
  }
}
async function crash(){
  const current=client;
  assert.ok(current?.url && current.process.exitCode===null,'No Client to crash');
  assert.equal(current.process.kill(),true,'Crash signal not sent');
  const guard=setTimeout(()=>current.process.kill(),5000);
  try{await current.exit;}finally{clearTimeout(guard);client=null;}
  await assert.rejects(fetch(current.url+'/api/config',{signal:AbortSignal.timeout(3000)}));
}
async function unusedPort(except){
  const server=net.createServer();
  await new Promise((resolve,reject)=>{server.once('error',reject);server.listen(0,'127.0.0.1',resolve);});
  const port=server.address().port;
  await new Promise(resolve=>server.close(resolve));
  if(port===except)return unusedPort(except);
  return port;
}
async function post(url,endpoint,data){
  const {csrf}=await(await fetch(url+'/api/session')).json();
  const response=await fetch(url+endpoint,{method:'POST',headers:{Origin:url,'X-Ultra-CSRF':csrf,'Content-Type':'application/json'},
    body:JSON.stringify(data),signal:AbortSignal.timeout(90000)});
  assert.equal(response.status,200);
  return response.json();
}
async function state(){
  // Only fixed status and diagnostic codes. Never log profile, identifier or token.
  const v=await browser.evaluate('({state:byId("studio-state").dataset.state||"",pending:studioBridgePending,diagnostic:studioBridgeState?.diagnostic||"",error:studioBridgeState?.error||""})');
  const safe=s=>typeof s==='string'&&/^[a-z_:]{0,100}$/.test(s)?s:'unknown';
  return {state:safe(v.state),pending:v.pending===true,diagnostic:safe(v.diagnostic),error:safe(v.error)};
}
async function until(expression){
  for(let i=0;i<600;i++){
    if(await browser.evaluate(expression))return;
    await delay(100);
  }
  throw Error('DOM deadline at '+stage);
}
async function expectState(expected){
  for(let i=0;i<600;i++){
    const s=await state();
    if(!s.pending && s.state===expected)return s;
    if(!s.pending && s.state==='error'&&expected!=='error'){
      throw Error('Bridge '+stage+' failed: '+JSON.stringify(s));
    }
    if(!s.pending && s.state==='degraded'&&expected==='verified'){
      throw Error('Bridge '+stage+' degraded: '+JSON.stringify(s));
    }
    await delay(100);
  }
  throw Error('Bridge '+stage+' deadline: '+JSON.stringify(await state()));
}
async function click(id){
  // A genuine trusted Chrome mouse event, not a fabricated clipboard result.
  const pos=await browser.evaluate('(()=>{const e=byId('+JSON.stringify(id)+');e.scrollIntoView({block:"center"});const r=e.getBoundingClientRect();return {x:r.x+r.width/2,y:r.y+r.height/2};})()');
  await browser.call('Input.dispatchMouseEvent',{type:'mousePressed',x:pos.x,y:pos.y,button:'left',clickCount:1});
  await browser.call('Input.dispatchMouseEvent',{type:'mouseReleased',x:pos.x,y:pos.y,button:'left',clickCount:1});
}
async function openPanel(url,number){
  browser=await chromeSession(url,path.join(root,'chrome-'+number));
  await until('document.querySelectorAll(".manager").length===1');
  await browser.evaluate('byId("nav-studio").click()');
  await until('!byId("studio-toggle").disabled');
  browser.setDialogAcceptance(true);
}
async function check(expected){
  await browser.evaluate('byId("studio-check").click()');
  return expectState(expected);
}
async function icacls(args){
  const p=spawn('icacls.exe',args,{windowsHide:true,stdio:'ignore'});
  assert.equal(await new Promise(resolve=>p.once('exit',resolve)),0,'Fixture ACL operation failed');
}
async function seedHistory(){
  // Seed a real SQLite chat record via the existing storage API in the
  // disposable profile only; no inference, no direct SQL mutation.
  const script='import sys;from pathlib import Path;from chat_store import manage_chat,append_exchange; p=Path(sys.argv[1]); c=manage_chat(p,"create",{"title":"QA preserved chat","target":{"manager_id":"qa-manager","slot_id":"slot1","model_id":"qa-model"}}); append_exchange(p,"qa-manager","slot1","qa-model","QA preserved prompt","QA preserved answer",chat_id=c["chat_id"]); print(c["chat_id"])';
  const child=spawn('py',['-3.12','-X','utf8','-B','-c',script,profile],{cwd:here,windowsHide:true,stdio:['ignore','pipe','ignore']});
  let output='';
  child.stdout.on('data',c=>output+=c);
  assert.equal(await new Promise(resolve=>child.once('close',resolve)),0,'Synthetic history seed failed');
  const id=output.trim();
  assert.match(id,/^[a-f0-9]{32}$/);
  return id;
}
try{
  await fs.mkdir(resultDir,{recursive:true});
  const fixtureInfo=JSON.parse(await nextLine());
  const inferenceCount=async()=> (await(await fetch(fixtureInfo.upstream+'/__qa/metrics')).json()).requests;
  assert.equal(await inferenceCount(),0,'Unexpected generation at fixture start');
  stage='start';
  let url=await start();
  for(const name of ['managers.json','qa-cert.pem','qa-token.txt'])
    await fs.copyFile(path.join(managerProfile,name),path.join(profile,name));
  const beforeConfig=await fs.readFile(path.join(profile,'managers.json'));
  const historyId=await seedHistory();
  const getHistory=async base=>{
    const response=await fetch(base+'/api/chat/history?chat_id='+historyId);
    assert.equal(response.status,200);
    return (await response.json()).messages;
  };
  const beforeHistory=await getHistory(url);
  assert.equal(beforeHistory.length,2);
  stage='open';
  await openPanel(url,1);
  await expectState('disabled');
  stage='consent_cancel';
  browser.setDialogAcceptance(false);
  await browser.evaluate('byId("studio-toggle").click()');
  await expectState('disabled');
  assert.equal(await fs.stat(path.join(profile,'bridge-discovery.json')).then(()=>true,()=>false),false);
  stage='activation';
  browser.setDialogAcceptance(true);
  await browser.evaluate('byId("studio-toggle").click()');
  await expectState('unverified');
  results.activation=true;
  stage='initial_check';
  await check('verified');
  results.check=true;
  const fields=await browser.evaluate('({profile:byId("studio-path").value,id:byId("studio-id").value})');
  assert.ok(path.resolve(fields.profile).toLowerCase()===path.resolve(profile).toLowerCase(),'Profile path mismatch');
  assert.match(fields.id,/^[a-f0-9]{32}$/);
  const tokenPath=path.join(profile,'bridge-wua.token');
  const token=(await fs.readFile(tokenPath,'ascii')).trim();
  assert.ok(!(await browser.evaluate('document.documentElement.outerHTML.includes('+JSON.stringify(token)+')')),'Secret in DOM');
  const publicState=await post(url,'/api/studio-bridge',{action:'status'});
  assert.ok(!JSON.stringify(publicState).includes(token),'Secret in browser API');
  const cat=await fetch(url+'/bridge/v1/models',{headers:{Authorization:'Bearer '+token}});
  assert.equal(cat.status,200);
  assert.ok((await cat.json()).bridge_id===fields.id,'Catalog identity mismatch');
  const discoveryPath=path.join(profile,'bridge-discovery.json');
  const descriptor=JSON.parse(await fs.readFile(discoveryPath,'utf8'));
  stage='duplicate_launcher';
  const duplicate=launch();
  const guard=setTimeout(()=>duplicate.process.kill(),15000);
  try{assert.equal(await duplicate.exit,0,'Duplicate source launcher did not exit normally');}finally{clearTimeout(guard);}
  assert.equal(Number(await fs.readFile(path.join(profile,'.web-client.port'),'ascii')),Number(new URL(url).port));
  assert.ok(JSON.parse(await fs.readFile(discoveryPath,'utf8')).launch_identity===descriptor.launch_identity,'Duplicate Bridge');
  results.duplicate=true;
  stage='clipboard';
  await browser.call('Browser.grantPermissions',{origin:url,permissions:['clipboardReadWrite','clipboardSanitizedWrite']});
  await browser.call('Page.bringToFront');
  for(const [id,expected] of [['studio-copy-path',fields.profile],['studio-copy-id',fields.id],
      ['studio-copy-all','Защищённый путь профиля: '+fields.profile+'\nBridge ID: '+fields.id]]){
    await browser.evaluate('byId("studio-copy-note").textContent=""');
    await click(id);
    await until('byId("studio-copy-note").textContent==="Скопировано."');
    const copied=await browser.evaluate('navigator.clipboard.readText()');
    assert.ok(!copied.includes(token),'Secret in clipboard');
    assert.ok((id==='studio-copy-all'?copied.replace(/\r\n/g,'\n'):copied)===expected,'Clipboard fields mismatch: '+id);
  }
  results.clipboard=true;
  // Screenshot contains only sanitized placeholders, never private path or ID.
  await browser.evaluate('byId("studio-path").value="[защищённый профиль]";byId("studio-id").value="[Bridge ID]";window.scrollTo(0,0)');
  const screenshot=await browser.call('Page.captureScreenshot',{format:'png'});
  await fs.writeFile(path.join(resultDir,'studio-bridge.png'),Buffer.from(screenshot.data,'base64'));
  stage='malformed_discovery';
  const raw=await fs.readFile(discoveryPath);
  try{
    await fs.writeFile(discoveryPath,'broken fixture');
    await check('error');
    assert.equal(await browser.evaluate('byId("studio-copy-all").disabled'),true);
  }finally{await fs.writeFile(discoveryPath,raw);}
  await check('verified');
  stage='hostile_acl';
  await icacls([tokenPath,'/grant','*S-1-1-0:R']);
  try{
    const denied=await check('error');
    assert.equal(denied.diagnostic,'metadata:unsafe_profile_acl');
  }finally{await icacls([tokenPath,'/remove:g','*S-1-1-0']);}
  await check('verified');
  results.negative_acl=true;
  assert.deepEqual(browser.errors,[]);
  stage='restart_enabled';
  await browser.close();browser=null;
  await stop();
  assert.equal(await fs.stat(discoveryPath).then(()=>true,()=>false),false);
  url=await start();
  await openPanel(url,2);
  await expectState('unverified');
  assert.ok(await browser.evaluate('byId("studio-id").value')===fields.id,'Bridge ID changed after restart');
  assert.ok(JSON.parse(await fs.readFile(discoveryPath,'utf8')).launch_identity!==descriptor.launch_identity,'Launch identity not renewed');
  await check('verified');
  assert.deepEqual(await getHistory(url),beforeHistory);
  results.restore_enabled=true;
  // Kill the actual source PID, leave the valid descriptor/opt-in on disk,
  // and restart on a different port: no manual removal or re-consent.
  stage='crash_recovery';
  await browser.close();browser=null;
  const beforeCrash=JSON.parse(await fs.readFile(discoveryPath,'utf8'));
  const identityPath=path.join(profile,'bridge-identity.json');
  const beforeIdentity=await fs.readFile(identityPath);
  const beforeToken=await fs.readFile(tokenPath);
  const beforeOptIn=await fs.readFile(path.join(profile,'studio-bridge-opt-in.json'));
  const oldPort=Number(new URL(url).port);
  await crash();
  assert.deepEqual(JSON.parse(await fs.readFile(discoveryPath,'utf8')),beforeCrash,'Crash fixture lost stale descriptor');
  url=await start(await unusedPort(oldPort));
  assert.notEqual(Number(new URL(url).port),oldPort);
  const recovered=await post(url,'/api/studio-bridge',{action:'status'});
  const safeRecoveryCode=v=>typeof v==='string'&&/^[a-z_:]{1,100}$/.test(v)?v:'unknown';
  results.recovery_diagnostic={error:safeRecoveryCode(recovered.error),diagnostic:safeRecoveryCode(recovered.diagnostic)};
  assert.equal(recovered.state,'unverified','Crash recovery: '+JSON.stringify(results.recovery_diagnostic));
  assert.equal(recovered.enabled,true);
  const fresh=JSON.parse(await fs.readFile(discoveryPath,'utf8'));
  assert.ok(fresh.bridge_id===beforeCrash.bridge_id,'Bridge ID changed on crash recovery');
  assert.ok(fresh.launch_identity!==beforeCrash.launch_identity,'Launch identity unchanged after crash');
  assert.equal(fresh.origin,url);
  assert.ok(beforeIdentity.equals(await fs.readFile(identityPath)),'Identity changed');
  assert.ok(beforeToken.equals(await fs.readFile(tokenPath)),'Credential changed');
  assert.ok(beforeOptIn.equals(await fs.readFile(path.join(profile,'studio-bridge-opt-in.json'))),'Opt-in changed');
  assert.deepEqual(await getHistory(url),beforeHistory);
  await openPanel(url,4);
  await expectState('unverified');
  await check('verified');
  results.crash_recovery=true;
  results.port_change=true;
  stage='permission_revocation';
  try{
    const reduced=JSON.parse(beforeIdentity.toString('utf8'));
    reduced.permissions=[];
    await fs.writeFile(identityPath,JSON.stringify(reduced));
    assert.equal((await fetch(url+'/bridge/v1/health',{headers:{Authorization:'Bearer '+token}})).status,403);
    await check('error');
  }finally{await fs.writeFile(identityPath,beforeIdentity);}
  await check('verified');
  results.permission_revocation=true;
  stage='disable';
  await browser.evaluate('byId("nav-overview").click()');
  await until('!byId("overview").classList.contains("hidden")');
  await browser.evaluate('byId("nav-studio").click()');
  await until('!byId("studio-toggle").disabled');
  await browser.evaluate('byId("studio-toggle").click()');
  await expectState('disabled');
  assert.equal((await fetch(url+'/bridge/v1/health',{headers:{Authorization:'Bearer '+token}})).status,503);
  assert.equal(await browser.evaluate('byId("studio-copy-all").disabled'),true);
  assert.deepEqual(browser.errors,[]);
  stage='restart_disabled';
  await browser.close();browser=null;
  await stop();
  url=await start();
  await openPanel(url,3);
  await expectState('disabled');
  assert.ok(beforeConfig.equals(await fs.readFile(path.join(profile,'managers.json'))),'Manager registry changed');
  assert.deepEqual(await getHistory(url),beforeHistory);
  assert.deepEqual(browser.errors,[]);
  results.restore_disabled=true;results.history_preserved=true;
  assert.equal(await inferenceCount(),0,'Recovery dispatched generation');
  results.no_generation=true;
  results.status='PASS';
  console.log('Studio Bridge Chrome scenario PASS');
}catch(error){
  results.status='FAIL';results.stage=stage;
  if(browser)try{results.bridge_state=await state();}catch{}
  console.error('Studio Bridge failure stage:',stage,JSON.stringify(results.bridge_state||{}));
  throw error;
}finally{
  // Record safe evidence even when the first assertion fails.
  await fs.writeFile(path.join(resultDir,'studio-bridge.json'),JSON.stringify(results));
  try{if(browser)await browser.close();}finally{
    try{await stop();}finally{
      fixture.stdin.end('stop\n');
      const timer=setTimeout(()=>fixture.kill(),5000);
      try{await fixtureExit;}finally{clearTimeout(timer);lines.close();}
      await fs.rm(root,{recursive:true,force:true});
    }
  }
}
