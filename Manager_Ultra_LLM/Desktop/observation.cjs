"use strict";
// MGUI-02a: local OS observation only. No private config, network or process control.
const os = require("node:os");
const delay = ms => new Promise(resolve => setTimeout(resolve, ms));
const finite = n => typeof n === "number" && Number.isFinite(n) && n >= 0;
const boundedText = (s,max=128) => typeof s === "string" && s.length > 0 && s.length <= max ? s : null;
const gib = n => n / 1073741824;
function cpuCounters(rows) {
  if (!Array.isArray(rows) || !rows.length || rows.length > 4096) return null;
  let idle=0,total=0;
  for (const row of rows) {
    const t=row?.times;
    if (!t || !["user","nice","sys","idle","irq"].every(k=>finite(t[k]))) return null;
    idle+=t.idle;total+=t.user+t.nice+t.sys+t.idle+t.irq;
  }
  return finite(idle)&&finite(total)?{idle,total,count:rows.length}:null;
}
function cpuLoad(first,second) {
  const a=cpuCounters(first),b=cpuCounters(second);
  if (!a||!b||a.count!==b.count) return null;
  const total=b.total-a.total,idle=b.idle-a.idle;
  return total>0&&idle>=0&&idle<=total?100*(total-idle)/total:null;
}
async function readLocalHardware(api=os,wait=delay) {
  let cpu=null,ram=null;
  try {
    const first=api.cpus();
    await wait(250);
    const second=api.cpus();
    const counters=cpuCounters(second);
    if(counters)cpu={logical:counters.count,model:boundedText(second[0].model),utilization:cpuLoad(first,second)};
  }catch(_){}
  try{
    const total=api.totalmem(),free=api.freemem();
    if(finite(total)&&finite(free)&&total>0&&free<=total)ram={total:gib(total),free:gib(free)};
  }catch(_){}
  return {cpu,ram};
}
const byteCount = n => Number.isSafeInteger(n) && n >= 0;
function gpuMemory(row, prefix) {
  const total=row[prefix+"_total_bytes"], used=row[prefix+"_used_bytes"], free=row[prefix+"_free_bytes"];
  if (![total,used,free].every(byteCount) || used > total - free) return null;
  return {total,used,free};
}
function gpuUsage(value, limit) {
  return byteCount(value) && (!byteCount(limit) || value<=limit) ? value : null;
}
function projectGpu(source, now) {
  const absent = state => ({state, devices:null});
  if (source?.state!=="live") {
    return absent(["stale","unavailable"].includes(source?.state) ? source.state : "unknown");
  }
  if (!finite(source.sampled_at) || source.sampled_at>now/1000+5) return absent("unknown");
  if (now/1000-source.sampled_at>15) return absent("stale");
  if (!Array.isArray(source.value)) return absent("unknown");
  const devices=[], ids=new Set();
  for (const row of source.value) {
    if (!row || typeof row!=="object" || Array.isArray(row)) return absent("unknown");
    const id=boundedText(row.device_id)?.trim(), name=boundedText(row.name)?.trim();
    if (!id || !name || ids.has(id)) return absent("unknown");
    ids.add(id);
    const nvml=gpuMemory(row,"vram");
    const memory=nvml || gpuMemory(row,"dedicated");
    devices.push({id,name,luid:boundedText(row.windows_luid,16),
      memory_source:nvml?"NVML":memory?"WDDM":"unknown",
      total:memory?.total??null,used:memory?.used??null,free:memory?.free??null,
      dedicated:gpuUsage(row.dedicated_used_bytes,row.dedicated_total_bytes),
      shared:gpuUsage(row.shared_used_bytes,row.shared_limit_bytes),
      load:finite(row.utilization_pct)&&row.utilization_pct<=100?row.utilization_pct:null,
      temp:finite(row.temperature_c)?row.temperature_c:null});
  }
  return {state:"live",devices};
}
function projectManager(snapshot,identity,now=Date.now()) {
  // Accept only a previously authenticated transport result, never a renderer payload.
  // This is a shared-format projection, not authentication or a substitute for the API.
  if (!snapshot||!identity||!boundedText(identity.manager_id,64)||!boundedText(identity.client_id,64)||
      snapshot.schema!=="ultra.manager.live.v1"||snapshot.source!=="LIVE_HOST"||
      snapshot.manager_id!==identity.manager_id||snapshot.viewer_id!==identity.client_id||
      snapshot.admission_enabled!==false||snapshot.reservation_granted!==false||
      !Array.isArray(snapshot.slots)||snapshot.slots.length>256) return null;
  const stamp=typeof snapshot.generated_at_utc==="string"?Date.parse(snapshot.generated_at_utc):NaN;
  if(!Number.isFinite(stamp)||!finite(now)||now-stamp>30000||stamp-now>5000)return null;
  const control=snapshot.control;
  const validControl=control?.manager_id===identity.manager_id&&
    Array.isArray(control.slots)&&control.slots.length<=256&&Array.isArray(control.instances)&&control.instances.length<=256;
  const rows=[];
  const seen=new Set();
  for(const s of snapshot.slots){
    if(!boundedText(s?.slot_id,64)||seen.has(s.slot_id))return null;
    seen.add(s.slot_id);
    // Explicit control authorization is required; absent legacy data stays unknown.
    if(!validControl||s.availability==="denied")continue;
    const defs=control.slots.filter(x=>x?.slot_id===s.slot_id);
    if(defs.length!==1||defs[0].authorized!==true)continue;
    const id=boundedText(s.instance_id,128);
    const matches=control.instances.filter(x=>x?.slot_id===s.slot_id&&x.released===false);
    const exact=id&&matches.length===1&&matches[0].instance_id===id?matches[0]:null;
    let state="UNKNOWN";
    if(s.engine_state==="not_running"&&matches.length===0)state="STOPPED";
    else if(exact&&["STARTING","STOPPING","ERROR"].includes(exact.state))state=exact.state;
    else if(exact&&exact.state==="READY"&&s.engine_state==="ready"){
      if(s.availability==="busy")state="BUSY";
      else if(s.availability==="ready_unreserved")state="READY";
    }
    const model=exact?boundedText(exact.model_id):null;
    const observed={};
    if(Number.isInteger(s.api_port)&&s.api_port>0&&s.api_port<=65535)observed.port=s.api_port;
    if(s.protected===true)observed.protected=true;
    if(Array.isArray(s.models))observed.reported=s.models.slice(0,30).map(x=>boundedText(x)).filter(Boolean);
    if(s.scheduler&&["active","queued","capacity"].every(k=>Number.isSafeInteger(s.scheduler[k])&&s.scheduler[k]>=0)){
      const {active,queued,capacity}=s.scheduler;
      observed.scheduler={active,queued,capacity};
    }
    rows.push({...observed,slot:s.slot_id,instance:exact?id:null,model,mode:exact&&["cpu","cuda"].includes(exact.mode)?exact.mode.toUpperCase():null,state,
      context:exact&&Number.isSafeInteger(s.context_tokens)&&s.context_tokens>0?s.context_tokens:null});
  }
  let gpu=null;
  // Only fresh watchdog samples; legacy GPU0 is not a multi-device total.
  const g=validControl&&rows.length?control.gpu:null;
  if(g&&finite(g.age_seconds)&&g.age_seconds+(Math.max(0,now-stamp)/1000)<=20){
    if(Array.isArray(g.devices)&&g.devices.length>0&&g.devices.length<=64){
      const ids=new Set();
      const devices=g.devices.map(d=>{
        const id=boundedText(d?.uuid),name=boundedText(d?.name);
        if(!id||ids.has(id)||!name||!finite(d.total_gib)||d.total_gib<=0||!finite(d.used_gib)||d.used_gib>d.total_gib)return null;
        ids.add(id);return {id,name,total:d.total_gib,used:d.used_gib};
      });
      if(devices.every(Boolean))gpu={scope:"devices",devices,total:devices.reduce((a,d)=>a+d.total,0),used:devices.reduce((a,d)=>a+d.used,0)};
    }else if(finite(g.total_gib)&&g.total_gib>0&&finite(g.used_gib)&&g.used_gib<=g.total_gib){
      gpu={scope:"gpu0",devices:null,total:g.total_gib,used:g.used_gib};
    }
  }
  const m=snapshot.memory;
  const ram=m?.state==="live"&&finite(m.total_gib)&&m.total_gib>0&&finite(m.free_gib)&&m.free_gib<=m.total_gib?
    {total:m.total_gib,free:m.free_gib}:null;
  const models=Array.isArray(snapshot.models)?snapshot.models.slice(0,100).flatMap(item=>{
    const name=boundedText(item?.directory_name);
    return name&&item.evidence==="files_present_unverified"&&typeof item.metadata_detected==="boolean"?
      [{name,metadata:item.metadata_detected}]:[];
  }):null;
  const catalog=validControl&&rows.length&&Array.isArray(control.models)?control.models.slice(0,256).flatMap(item=>{
    const name=boundedText(item?.name);
    if(!name)return [];
    return [{name,files:item.installation_checked===true&&typeof item.files_present==="boolean"?item.files_present:null,
      checked:typeof item.runtime_checked==="boolean"?item.runtime_checked:null,
      running:Number.isSafeInteger(item.running_instances)&&item.running_instances>=0?item.running_instances:null}];
  }):null;
  const extension=snapshot.telemetry;
  const fresh=(seconds,ttl)=>finite(seconds)&&now/1000-seconds>=-5&&now/1000-seconds<=ttl;
  let telemetry=null;
  if(extension?.schema==="neuropolis.telemetry.v1"&&extension.manager_id===identity.manager_id&&
      extension.snapshot_utc===snapshot.generated_at_utc&&fresh(extension.sampled_at,30)){
    const source=s=>s?.state==="live"&&fresh(s.sampled_at,15)?s.value:null;
    const c=source(extension.cpu);
    const {state:gpuState, devices}=projectGpu(extension.gpu,now);
    const metric=v=>finite(v)?v:null;
    const scoped=new Map(rows.map(r=>[r.slot,r]));
    const engine=extension.engine;
    const details=[];
    for(const entry of Array.isArray(engine?.slots)?engine.slots:[]){
      const row=scoped.get(entry?.slot_id);
      if(!row||entry.instance_id!==(snapshot.slots.find(s=>s.slot_id===row.slot)?.instance_id??null))continue;
      const fields=(o,keys)=>Object.fromEntries(keys.map(k=>[k,metric(o?.[k])]));
      details.push({slot:row.slot,instance:boundedText(entry.instance_id),state:boundedText(entry.state),
        selection:entry.selection==="empty"?"empty":"selected",
        caps:Array.isArray(entry.capabilities)?entry.capabilities.filter(c=>["chat","vision","image","systemone"].includes(c)):[],
        error:boundedText(entry.error),mode:boundedText(entry.mode),model:boundedText(entry.model_id),
        nodes:Object.entries(entry.gpu_nodes||{}).filter(([id])=>/^[a-f0-9]{16}\/\d+$/.test(id)).map(([id,usage])=>{
          const [luid,node]=id.split("/");
          const matches=devices?.filter(device=>device.luid===luid);
          return {id:matches?.length===1?matches[0].id:id,node,used:metric(usage?.dedicated_gib),shared:metric(usage?.shared_gib)};
        }),memory:fields(entry.memory_gib,["working_set","private_commit","dedicated_gpu","shared_gpu"]),
        request:fields(entry.request,["first_token_s","prompt_tokens","output_tokens","current_tok_s","request_mean_tok_s"])});
    }
    telemetry={partial:snapshot.scope==="hardware_only",cpu:c?{model:boundedText(c.model),logical:metric(c.logical_threads),physical:metric(c.physical_cores),utilization:metric(c.utilization_pct)}:null,
      gpuState,devices,
      cli:boundedText(engine?.verified_cli),details};
  }
  return {...(telemetry?{telemetry}:{}),id:identity.manager_id,name:boundedText(snapshot.display_name)||identity.manager_id,stamp,ram,gpu,models,catalog,slots:validControl?rows:null};
}
module.exports={cpuLoad,readLocalHardware,projectManager};
