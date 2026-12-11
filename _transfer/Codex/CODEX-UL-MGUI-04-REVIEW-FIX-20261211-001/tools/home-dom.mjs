import assert from "node:assert/strict";
import fs from "node:fs/promises";
import path from "node:path";
import {pathToFileURL} from "node:url";
const {chromeSession}=await import(pathToFileURL(path.resolve("Client_Ultra_LLM/browser_qa_helpers.mjs")));
const [url,dir]=process.argv.slice(2);
const b=await chromeSession(url,path.join(dir,"chrome"));
const diagnostic=()=>b.evaluate(`({expectedOrigin:location.origin===${JSON.stringify(url)},ready:document.readyState,
  asset:!!document.querySelector('script[src="/client.js"]'),cards:document.querySelectorAll('article.manager').length,
  states:[...document.querySelectorAll("[data-gpu-state]")].map(x=>x.dataset.gpuState)})`);
try {
  console.log("initial page",JSON.stringify(await diagnostic()));
  await b.until('document.querySelectorAll("article.manager [data-gpu-state=live]").length===2');
  const actual=await b.evaluate(`[...document.querySelectorAll("article.manager")].map(card=>{
    const row=chatSnapshot.managers.find(r=>r.name===card.querySelector(".manager-name").textContent);
    const t=row.data.telemetry, summary=card.querySelector(".manager-memory-summary").textContent;
    return {manager:row.manager_id,online:row.status==="online",matched_manager:row.manager_id===t.manager_id,
      cpu:t.cpu.value.model,cpu_readback:card.textContent.includes(t.cpu.value.model),
      ram_total_gib:row.data.memory.total_gib, ram_installed_gib:row.data.memory.installed_gib??null,
      ram_readback:summary.includes((typeof row.data.memory.installed_gib==="number"?"Установлено ":"Всего ")+
        (row.data.memory.installed_gib??row.data.memory.total_gib).toFixed(1)+" GiB") &&
        summary.includes("Свободно "+row.data.memory.free_gib.toFixed(1)+" GiB"),
      source_age_s:Date.now()/1000-t.gpu.sampled_at,
      gpu:t.gpu.value.map(g=>{
        const el=[...card.querySelectorAll("[data-device-id]")].find(e=>e.dataset.deviceId===g.device_id);
        const p=g.memory_source==="NVML"?"vram":"dedicated";
        const sizes=["total","used","free"].map(k=>g[p+"_"+k+"_bytes"]);
        const gib=v=>(v/2**30).toFixed(1);
        return {name:g.name,matched_device:!!el,source:g.memory_source,bytes:sizes,
          tuple_readback:!!el && el.textContent.includes("VRAM "+g.memory_source+" "+gib(sizes[1])+" / "+gib(sizes[0])+" GiB · свободно "+gib(sizes[2])+" GiB"),
          identity_readback:!!el && el.textContent.includes(g.name+" ("+g.device_id+")")};
      })};
  })`);
  console.log("readback",JSON.stringify(actual));
  assert.deepEqual(actual.map(x=>x.manager).sort(),["instrument-0","instrument-1"]);
  for(const a of actual){
    assert.ok(a.online&&a.matched_manager&&a.cpu_readback&&a.ram_readback&&a.ram_total_gib>0);
    assert.ok(a.source_age_s>=-5&&a.source_age_s<=15&&a.gpu.length>0);
    assert.ok(a.gpu.every(g=>g.matched_device&&g.tuple_readback&&g.identity_readback&&["NVML","WDDM"].includes(g.source)));
  }
  assert.deepEqual(b.errors,[]);
  await fs.writeFile(path.join(dir,"result.json"),JSON.stringify({status:"PASS",physical_hosts:1,managers:actual,exceptions:b.errors},null,2));
  console.log("Packaged Client DOM matches CPU, RAM, GPU identity, full tuple and source for both real Managers");
} catch(e) {
  console.error("page at failure",JSON.stringify(await diagnostic()),"JS exceptions",b.errors);
  throw e;
} finally {await b.close();}
