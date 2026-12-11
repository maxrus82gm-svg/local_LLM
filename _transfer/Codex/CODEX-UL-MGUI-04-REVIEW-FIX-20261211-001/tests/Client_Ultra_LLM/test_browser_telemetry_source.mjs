// RF-04: real Chrome and Client assets, deterministic synthetic status via the SOURCE fixture.
import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import fs from "node:fs/promises";
import path from "node:path";
import readline from "node:readline";
import {fileURLToPath} from "node:url";
import {chromeSession} from "./browser_qa_helpers.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const scratch = process.env.UL_QA_ROOT || path.resolve(here, "../Test/ci/tmp");
await fs.mkdir(scratch, {recursive:true});
const root = await fs.mkdtemp(path.join(scratch, "telemetry-source-"));
const fixture = path.join(root, "fixture");
await fs.mkdir(fixture);
const GiB = 2 ** 30;
const nv = {vram_total_bytes:8*GiB, vram_used_bytes:0, vram_free_bytes:8*GiB};
const wd = {dedicated_total_bytes:10*GiB, dedicated_used_bytes:6*GiB, dedicated_free_bytes:4*GiB,
  shared_used_bytes:2*GiB, shared_limit_bytes:16*GiB};
const twin = (device_id, fields={})=>({device_id, name:"Twin", utilization_pct:0, ...fields});
const gpu = (value, fields={})=>({state:"live", value, ...fields});
function manager(id, source) {
  const stamp=Date.now()/1000;
  const utc=new Date(stamp*1000).toISOString();
  const data={manager_id:id, generated_at_utc:utc, host:id+"-host", slots:[], models:[],
    memory:{state:"live", total_gib:8, free_gib:3}, control:{slots:[], instances:[], models:[]}};
  data.telemetry={schema:"neuropolis.telemetry.v1", manager_id:id, sampled_at:stamp, snapshot_utc:utc,
    cpu:{state:"live", sampled_at:stamp, value:{model:"Test CPU", utilization_pct:10}},
    gpu:{sampled_at:stamp,...source}, engine:{slots:[]}};
  return {manager_id:id, name:id, status:"online", data};
}
const file=path.join(fixture,"telemetry.json");
async function write(first, second, normalize=true) {
  const managers=[manager("fixture-A",first),manager("fixture-B",second)];
  await fs.writeFile(file+".next",JSON.stringify({normalize,managers}));
  await fs.rename(file+".next",file);
}
const checks=[];
let host,browser;
try {
  const good=gpu([twin("g1",nv)]);
  await write(good,good);
  host=spawn(process.env.UL_QA_PYTHON || "python",
    ["-B",path.join(here,"offline_stream_host.py"),fixture,"--gpu-fixture"],
    {windowsHide:true,stdio:["pipe","pipe","inherit"]});
  const lines=readline.createInterface({input:host.stdout});
  let timer;
  const ready=await Promise.race([
    once(lines,"line").then(([line])=>JSON.parse(line)),
    once(host,"exit").then(([code])=>{throw Error("Fixture exited during startup: "+code);}),
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error("Fixture startup deadline")),20000);})
  ]).finally(()=>{clearTimeout(timer);lines.close();});
  browser=await chromeSession("about:blank",path.join(root,"chrome"));
  await browser.call("Page.navigate",{url:ready.url});
  await browser.until('document.querySelectorAll("article.manager").length===2');
  const cards=()=>browser.evaluate(`[...document.querySelectorAll("article.manager")].map(card=>({
    manager:card.querySelector(".manager-name").textContent,
    gpu:card.querySelector("[data-gpu-state]")?.dataset.gpuState,
    text:card.querySelector("[data-gpu-state]")?.textContent,
    devices:[...card.querySelectorAll("[data-device-id]")].map(d=>({id:d.dataset.deviceId,text:d.textContent}))
  }))`);
  async function phase(first,second=good,normalize=true){
    await write(first,second,normalize);
    await browser.evaluate("readStatus()");
    const rows=await cards();
    assert.deepEqual(rows.map(r=>r.manager),["fixture-A","fixture-B"]);
    return rows;
  }
  // Skip Python normalization for this case to exercise the renderer's own trust boundary.
  let [a,b]=await phase(gpu([null,twin("valid",nv)]),good,false);
  assert.equal(a.gpu,"unknown"); assert.equal(a.devices.length,0); assert.equal(b.devices.length,1);
  checks.push("raw malformed status cannot interrupt either Manager card");
  [a,b]=await phase(gpu([twin("g1",{...nv,...wd}),twin("g2",{...wd,vram_total_bytes:8*GiB})]));
  assert.deepEqual(a.devices.map(d=>d.id),["g1","g2"]); assert.deepEqual(b.devices.map(d=>d.id),["g1"]);
  assert.ok(a.devices.every(d=>d.text.includes("Twin")));
  assert.match(a.devices[0].text,/NVML.*0\.0\s*\/\s*8\.0 GiB.*свободно 8\.0/);
  assert.match(a.devices[1].text,/WDDM.*6\.0\s*\/\s*10\.0 GiB.*свободно 4\.0/);
  assert.match(a.devices[1].text,/shared 2\.0 GiB/);
  checks.push("two Manager namespaces, same GPU names, coherent NVML and WDDM tuples");
  for (const normalize of [true,false]){
    for (const invalid of [null,"gpu",1,[],{device_id:"g"},{name:"GPU"},
                           {device_id:" ",name:"GPU"},twin("g1",{name:"conflict"})]){
      [a,b]=await phase(gpu([twin("g1",nv),invalid]),good,normalize);
      assert.equal(a.gpu,"unknown"); assert.equal(a.devices.length,0); assert.equal(b.devices.length,1);
    }
  }
  checks.push("malformed and duplicate identity isolated at transport and renderer");
  [a]=await phase(gpu([twin("partial",{vram_total_bytes:8*GiB,dedicated_used_bytes:6*GiB,utilization_pct:"0"})]));
  assert.match(a.devices[0].text,/VRAM —/); assert.doesNotMatch(a.devices[0].text,/GPU 0|VRAM 0/);
  [a]=await phase(gpu([twin("invalid",{...wd,...nv,vram_used_bytes:9*GiB,utilization_pct:101})]),good,false);
  assert.match(a.devices[0].text,/WDDM.*6\.0\s*\/\s*10\.0 GiB/);
  assert.doesNotMatch(a.devices[0].text,/GPU 101%/);
  checks.push("unknown memory and malformed utilization never become zero");
  for(const state of ["stale","unavailable","unknown"]){
    [a]=await phase(gpu([twin("old",nv)],{state}));
    assert.equal(a.gpu,state);assert.equal(a.devices.length,0);assert.doesNotMatch(a.text,/Twin|GiB/);
  }
  [a]=await phase(gpu([twin("late",nv)],{sampled_at:Date.now()/1000-60}));
  assert.equal(a.gpu,"stale");assert.equal(a.devices.length,0);
  checks.push("explicit states and expired source remain distinguishable");
  await phase(good,good);
  // Advance wall time on this test page only. The application's real expiry timer runs normally.
  await browser.call("Network.enable");
  await browser.call("Network.setBlockedURLs",{urls:["*/api/status"]});
  await browser.evaluate("window.visibleGpu=[...document.querySelectorAll('[data-gpu-state=live]')];window.originalNow=Date.now;Date.now=()=>window.originalNow()+20000");
  await browser.until('document.querySelectorAll("[data-gpu-state=stale]").length===2 && !document.querySelector("[data-device-id]")');
  assert.ok(await browser.evaluate("window.visibleGpu.length===2 && window.visibleGpu.every(group=>group.isConnected && group.dataset.gpuState==='stale')"));
  await browser.evaluate("Date.now=window.originalNow");
  await browser.call("Network.setBlockedURLs",{urls:[]});
  [a,b]=await phase(good,good);
  assert.equal(a.gpu,"live"); assert.equal(b.gpu,"live");
  checks.push("expiry removes numeric labels without another fetch and fresh data recovers");
  assert.deepEqual(browser.errors,[]);
  console.log(JSON.stringify({status:"PASS",scope:"Chrome / SOURCE Client / synthetic GPU fixture",checks,exceptions:browser.errors}));
} finally {
  try {
    if(browser) await browser.close();
  } finally {
    if(host && host.exitCode===null && host.signalCode===null){
      const ended=once(host,"exit");
      host.stdin.end("stop\n");
      const timeout=setTimeout(()=>host.kill(),6000);
      try{await ended;}finally{clearTimeout(timeout);}
    }
  }
}
