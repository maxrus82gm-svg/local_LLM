// Actual Client HTTP routes + isolated TLS Manager and Chrome. No production.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import path from 'node:path';
import readline from 'node:readline';
import {spawn} from 'node:child_process';
import {fileURLToPath} from 'node:url';
import {chromeSession, delay} from './browser_qa_helpers.mjs';

const here=path.dirname(fileURLToPath(import.meta.url));
const rootBase=process.env.UL_QA_ROOT || path.resolve(here,'../Test/ci');
await fs.mkdir(rootBase,{recursive:true});
const root=await fs.mkdtemp(path.join(rootBase,'studio-bridge-'));
const profile=path.join(root,'fixture');
const fixture=spawn('py',['-3.12','-X','utf8','-B',path.join(here,'offline_stream_host.py'),profile,'--studio-bridge'],
  {windowsHide:true,stdio:['pipe','pipe','pipe']});
const lines=readline.createInterface({input:fixture.stdout});
const exit=new Promise(resolve=>fixture.once('exit',resolve));
let browser;
const nextLine=()=>new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{lines.off('line',done);reject(Error('Studio Bridge fixture deadline'));},30000);
  function done(line){clearTimeout(timer);resolve(line);}
  lines.once('line',done);
});
try{
  const host=JSON.parse(await nextLine());
  browser=await chromeSession(host.url,path.join(root,'chrome'));
  const {evaluate,call}=browser;
  const until=async expression=>{
    for(let i=0;i<900;i++){if(await evaluate(expression))return;await delay(100);}
    throw Error("DOM deadline: "+expression);
  };
  await until('document.querySelectorAll(".manager").length===1');
  await evaluate('byId("nav-studio").click()');
  await until('byId("studio-state").dataset.state==="disabled"');
  browser.setDialogAcceptance(false);
  await evaluate('byId("studio-toggle").click()');
  assert.equal(await evaluate('byId("studio-state").dataset.state'),'disabled');
  browser.setDialogAcceptance(true);
  await evaluate('byId("studio-toggle").click()');
  await until('byId("studio-state").dataset.state==="unverified" && !byId("studio-check").disabled');
  await evaluate('byId("studio-check").click()');
  // ACL checks are bounded explicit operations on a Windows runner.
  for(let i=0;i<600;i++){
    if(await evaluate('["verified","degraded","error"].includes(byId("studio-state").dataset.state)&&!byId("studio-check").disabled'))break;
    await delay(100);
  }
  assert.equal(await evaluate('byId("studio-state").dataset.state'),'verified');
  const fields=await evaluate('({profile:byId("studio-path").value,id:byId("studio-id").value})');
  assert.equal(path.resolve(fields.profile).toLowerCase(),path.resolve(profile).toLowerCase());
  assert.match(fields.id,/^[a-f0-9]{32}$/);
  const token=(await fs.readFile(path.join(profile,'bridge-wua.token'),'ascii')).trim();
  assert.equal(await evaluate('document.documentElement.outerHTML.includes('+JSON.stringify(token)+')'),false);
  const {csrf}=await(await fetch(host.url+'/api/session')).json();
  const state=await(await fetch(host.url+'/api/studio-bridge',{method:'POST',headers:{Origin:host.url,'X-Ultra-CSRF':csrf,'Content-Type':'application/json'},body:'{"action":"status"}'})).text();
  assert.equal(state.includes(token),false);
  const cat=await fetch(host.url+'/bridge/v1/models',{headers:{Authorization:'Bearer '+token}});
  assert.equal(cat.status,200);
  assert.equal((await cat.json()).bridge_id,fields.id);
  // Real clipboard actions (secure loopback origin), no fake writeText.
  await call('Browser.grantPermissions',{origin:host.url,permissions:['clipboardReadWrite','clipboardSanitizedWrite']});
  for(const [id,expected] of [['studio-copy-path',fields.profile],['studio-copy-id',fields.id],
      ['studio-copy-all','Защищённый путь профиля: '+fields.profile+'\nBridge ID: '+fields.id]]){
    await evaluate('byId("studio-copy-note").textContent="";byId('+JSON.stringify(id)+').click()');
    await until('byId("studio-copy-note").textContent==="Скопировано."');
    const copied=await evaluate('navigator.clipboard.readText()');
    assert.ok(!copied.includes(token),"Secret in clipboard");
    assert.ok(copied===expected,"Clipboard fields mismatch");
  }
  // Redact the private synthetic path and identifier in the published image.
  await evaluate('byId("studio-path").value="[защищённый профиль]";byId("studio-id").value="[Bridge ID]"');
  const screenshot=await call('Page.captureScreenshot',{format:'png'});
  const resultDir=path.resolve(here,'../Test/ci/results');
  await fs.mkdir(resultDir,{recursive:true});
  await fs.writeFile(path.join(resultDir,'studio-bridge.png'),Buffer.from(screenshot.data,'base64'));
  // Actual malformed discovery and hostile ACL on synthetic credentials only.
  const discoveryPath=path.join(profile,'bridge-discovery.json');
  const tokenPath=path.join(profile,'bridge-wua.token');
  const raw=await fs.readFile(discoveryPath);
  const verify=async state=>{
    await evaluate('byId("studio-check").click()');
    await until('!byId("studio-check").disabled && byId("studio-state").dataset.state==='+JSON.stringify(state));
  };
  const icacls=async args=>{
    const p=spawn('icacls.exe',args,{windowsHide:true,stdio:'ignore'});
    assert.equal(await new Promise(resolve=>p.once('exit',resolve)),0,'Fixture ACL operation failed');
  };
  try{
    await fs.writeFile(discoveryPath,'malformed fixture');
    await verify('error');
    assert.equal(await evaluate('byId("studio-copy-all").disabled'),true);
  }finally{await fs.writeFile(discoveryPath,raw);}
  await verify('verified');
  await icacls([tokenPath,'/grant','*S-1-1-0:R']);
  try{await verify('error');}finally{await icacls([tokenPath,'/remove:g','*S-1-1-0']);}
  await verify('verified');
  // Refresh/section navigation; no change to the underlying Client/Manager.
  await evaluate('byId("nav-overview").click()');
  await until('!byId("overview").classList.contains("hidden")');
  await evaluate('byId("nav-studio").click()');
  await until('byId("studio-id").value==='+JSON.stringify(fields.id));
  await evaluate('byId("studio-toggle").click()');
  await until('byId("studio-state").dataset.state==="disabled"');
  assert.equal(await evaluate('byId("studio-copy-all").disabled'),true);
  assert.equal((await fetch(host.url+'/bridge/v1/health',{headers:{Authorization:'Bearer '+token}})).status,503);
  assert.equal(await evaluate('document.querySelectorAll(".manager").length'),1);
  assert.deepEqual(browser.errors,[]);
  await fs.writeFile(path.join(resultDir,'studio-bridge.json'),JSON.stringify({status:'PASS',scope:'Windows Chrome isolated source, synthetic TLS Manager, real clipboard and v1 GET; production NOT RUN'}));
  console.log('Studio Bridge Chrome scenario PASS');
}finally{
  if(browser)await browser.close();
  fixture.stdin.end('stop\n');
  const timer=setTimeout(()=>fixture.kill(),5000);
  try{await exit;}finally{clearTimeout(timer);lines.close();}
  await fs.rm(root,{recursive:true,force:true});
}
