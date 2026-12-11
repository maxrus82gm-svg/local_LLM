"use strict";
// Unit tests: no real OS, TLS endpoint or model. The same projector is used by window.cjs.
const {test}=require("node:test");
const assert=require("node:assert/strict");
const {cpuLoad,readLocalHardware,projectManager}=require("../observation.cjs");
const cpu=(user,idle)=>({model:"Synthetic CPU",times:{user,nice:0,sys:0,idle,irq:0}});
const now=Date.parse("2026-12-02T00:00:00Z");
const identity={manager_id:"m",client_id:"c"};
test("catalog distinguishes missing, empty and observed markers without declaring readiness",()=>{
  const s=sample();
  assert.equal(projectManager(s,identity,now).models,null);
  s.models=[];
  assert.deepEqual(projectManager(s,identity,now).models,[]);
  s.models.push({directory_name:"A",metadata_detected:true,evidence:"files_present_unverified",private:"omit"},
    {directory_name:"B",metadata_detected:false,evidence:"files_present_unverified"},
    {directory_name:"bad",metadata_detected:"true",evidence:"files_present_unverified"});
  assert.deepEqual(projectManager(s,identity,now).models,[{name:"A",metadata:true},{name:"B",metadata:false}]);
});
function sample(){
  return {schema:"ultra.manager.live.v1",source:"LIVE_HOST",manager_id:"m",viewer_id:"c",
    admission_enabled:false,reservation_granted:false,generated_at_utc:new Date(now).toISOString(),
    memory:{state:"live",total_gib:64,free_gib:40},slots:[{slot_id:"s1",instance_id:"i1",engine_state:"ready",
      availability:"ready_unreserved",context_tokens:65536}],
    control:{manager_id:"m",slots:[{slot_id:"s1",authorized:true}],instances:[
      {slot_id:"s1",instance_id:"i1",released:false,model_id:"model",mode:"cuda",state:"READY"}],
      gpu:{age_seconds:1,devices:[{uuid:"GPU-1",name:"A",total_gib:16,used_gib:4},{uuid:"GPU-2",name:"B",total_gib:8,used_gib:2}]}}};
}
test("authorized slot details and catalogue expose only projected fields",()=>{
  const s=sample();
  Object.assign(s.slots[0],{api_port:8020,protected:true,models:["observed"],scheduler:{active:0,queued:1,capacity:2,secret:1}});
  s.control.models=[{name:"model",installation_checked:true,files_present:false,runtime_checked:false,running_instances:0,secret:1}];
  const row=projectManager(s,identity,now);
  assert.deepEqual(row.slots[0].scheduler,{active:0,queued:1,capacity:2});
  assert.equal(row.slots[0].port,8020);
  assert.deepEqual(row.catalog,[{name:"model",files:false,checked:false,running:0}]);
  s.control.slots[0].authorized=false;
  assert.equal(projectManager(s,identity,now).catalog,null);
});
test("CPU deltas, genuine zero, reset and unknown",()=>{
  assert.equal(cpuLoad([cpu(10,20)],[cpu(20,50)]),25);
  assert.equal(cpuLoad([cpu(10,20)],[cpu(10,30)]),0);
  assert.equal(cpuLoad([cpu(10,20)],[cpu(10,20)]),null);
  assert.equal(cpuLoad([cpu(10,20)],[cpu(1,2)]),null);
  assert.equal(cpuLoad([cpu(10,20)],[]),null);
});
test("local hardware uses injected OS source; failure not zero",async()=>{
  let calls=0;
  const r=await readLocalHardware({cpus:()=>++calls===1?[cpu(10,20)]:[cpu(20,50)],
    totalmem:()=>64*2**30,freemem:()=>40*2**30},async()=>{});
  assert.deepEqual(r,{cpu:{logical:1,model:"Synthetic CPU",utilization:25},ram:{total:64,free:40}});
  assert.deepEqual(await readLocalHardware({cpus:()=>{throw Error("x")},totalmem:()=>1,freemem:()=>2},async()=>{}),{cpu:null,ram:null});
});
test("shared snapshot projects exact instance and per-device VRAM",()=>{
  const r=projectManager(sample(),identity,now);
  assert.deepEqual(r.ram,{total:64,free:40});
  assert.equal(r.gpu.total,24);assert.equal(r.gpu.used,6);
  assert.deepEqual(r.slots,[{slot:"s1",instance:"i1",model:"model",mode:"CUDA",state:"READY",context:65536}]);
});
test("foreign identity, contract mismatch and stale snapshot fail closed",()=>{
  for(const [key,value] of [["manager_id","other"],["viewer_id","other"],["schema","unknown"],["source","synthetic"],["admission_enabled",true],["reservation_granted",true]]){
    const s=sample();s[key]=value;assert.equal(projectManager(s,identity,now),null,key);
  }
  assert.equal(projectManager(sample(),identity,now+30001),null);
  assert.equal(projectManager(sample(),identity,now-5001),null);
});
test("denied slots and missing legacy authorization do not expose identity",()=>{
  const s=sample();s.control.slots[0].authorized=false;
  assert.deepEqual(projectManager(s,identity,now).slots,[]);
  assert.equal(projectManager(s,identity,now).gpu,null);
  s.control.slots[0].authorized=true;s.slots[0].availability="denied";
  assert.deepEqual(projectManager(s,identity,now).slots,[]);
  delete s.control;assert.equal(projectManager(s,identity,now).slots,null);
});
test("stale instance never READY; stopped, busy and transitional states",()=>{
  const s=sample();s.slots[0].instance_id="other";
  assert.equal(projectManager(s,identity,now).slots[0].state,"UNKNOWN");
  assert.equal(projectManager(s,identity,now).slots[0].model,null);
  s.slots[0].instance_id="i1";s.slots[0].availability="busy";
  assert.equal(projectManager(s,identity,now).slots[0].state,"BUSY");
  s.control.instances[0].state="STOPPING";
  assert.equal(projectManager(s,identity,now).slots[0].state,"STOPPING");
  s.control.instances=[];s.slots[0].engine_state="not_running";
  assert.equal(projectManager(s,identity,now).slots[0].state,"STOPPED");
});
test("GPU stale, invalid, duplicate, GPU0 fallback; unknown RAM",()=>{
  const s=sample();s.control.gpu.age_seconds=21;
  assert.equal(projectManager(s,identity,now).gpu,null);
  s.control.gpu.age_seconds=0;s.control.gpu.devices[1].uuid="GPU-1";
  assert.equal(projectManager(s,identity,now).gpu,null);
  s.control.gpu.devices[1].uuid="GPU-2";s.control.gpu.devices[1].used_gib=10;
  assert.equal(projectManager(s,identity,now).gpu,null);
  s.control.gpu={age_seconds:0,total_gib:8,used_gib:0};
  assert.equal(projectManager(s,identity,now).gpu.scope,"gpu0");
  assert.equal(projectManager(s,identity,now).gpu.used,0);
  s.memory={state:"unknown",total_gib:64,free_gib:0};
  assert.equal(projectManager(s,identity,now).ram,null);
});

test("v1 device and request metrics expire independently and require the observed instance",()=>{
  const s=sample();
  const stamp=now/1000;
  s.telemetry={schema:"neuropolis.telemetry.v1",manager_id:"m",snapshot_utc:s.generated_at_utc,
    sampled_at:stamp,cpu:{state:"live",sampled_at:stamp-16,value:{model:"Expired"}},
    gpu:{state:"live",sampled_at:stamp,value:[
      {device_id:"A",name:"Twin",vram_total_bytes:8,vram_used_bytes:0,vram_free_bytes:8,windows_luid:"000000000000000a"},
      {device_id:"B",name:"Twin",windows_luid:"000000000000000b"}]},
    engine:{slots:[{slot_id:"s1",instance_id:"other",request:{prompt_tokens:999}},
      {slot_id:"s1",instance_id:"i1",request:{prompt_tokens:9},gpu_nodes:{
        "000000000000000b/0":{dedicated_gib:0}}}]}};
  const v=projectManager(s,identity,now).telemetry;
  assert.equal(v.cpu,null);
  assert.deepEqual(v.devices.map(d=>[d.id,d.used]),[["A",0],["B",null]]);
  assert.equal(v.details.length,1);
  assert.equal(v.details[0].request.prompt_tokens,9);
  assert.deepEqual(v.details[0].nodes,[{id:"B",node:"0",used:0,shared:null}]);
  s.control.slots[0].authorized=false;
  assert.deepEqual(projectManager(s,identity,now).telemetry.details,[]);
  s.telemetry.manager_id="different";
  assert.equal(projectManager(s,identity,now).telemetry,undefined);
});

function gpuView(devices, source={}, manager="m") {
  const s=sample();
  s.manager_id=s.control.manager_id=manager;
  s.telemetry={schema:"neuropolis.telemetry.v1",manager_id:manager,snapshot_utc:s.generated_at_utc,
    sampled_at:now/1000,cpu:{state:"live",sampled_at:now/1000,value:{model:"Test CPU"}},
    gpu:{state:"live",sampled_at:now/1000,value:devices,...source},
    engine:{slots:[{slot_id:"s1",instance_id:"i1",gpu_nodes:{"000000000000000a/0":{dedicated_gib:0}}}]}};
  return projectManager(s,{...identity,manager_id:manager},now).telemetry;
}
const card=(fields={})=>({device_id:"A",name:"Twin",...fields});
test("RF-01 GPU malformed collection is unknown and other sources and nodes survive",()=>{
  for(const bad of [null,"gpu",1,[],{},card({device_id:" "}),card({name:""}),{name:"GPU"},{device_id:"id"}]){
    for (const list of [[bad,card()],[card(),bad]]) {
      const v=gpuView(list);
      assert.equal(v.gpuState,"unknown"); assert.equal(v.devices,null);
      assert.equal(v.cpu.model,"Test CPU"); assert.equal(v.details[0].nodes[0].id,"000000000000000a/0");
    }
  }
  assert.equal(gpuView({}).gpuState,"unknown");
  assert.deepEqual(gpuView([]).devices,[]);
});
test("RF-01 GPU source states and sensor bounds",()=>{
  for(const state of ["stale","unknown","unavailable"]){
    const v=gpuView([card()],{state});assert.equal(v.gpuState,state);assert.equal(v.devices,null);
  }
  assert.equal(gpuView([card()],{sampled_at:now/1000-16}).gpuState,"stale");
  assert.equal(gpuView([card()],{sampled_at:null}).gpuState,"unknown");
  const [g]=gpuView([card({utilization_pct:101,temperature_c:"5",dedicated_used_bytes:-1,shared_used_bytes:Infinity})]).devices;
  assert.deepEqual([g.load,g.temp,g.dedicated,g.shared],[null,null,null,null]);
});
test("RF-02 GPU ids are unique per snapshot, independent of name and Manager",()=>{
  for(const m of ["m","second"]){
    assert.deepEqual(gpuView([card(),card({device_id:"B"})],{},m).devices.map(d=>d.id),["A","B"]);
    for(const duplicate of [card(),card({name:"Different",vram_total_bytes:100})]){
      for(const rows of [[card(),duplicate],[duplicate,card()]]){
        const v=gpuView(rows,{},m);assert.equal(v.gpuState,"unknown");assert.equal(v.devices,null);
      }
    }
  }
});
test("RF-03 VRAM uses one complete bounded tuple and retains separate WDDM counters",()=>{
  const nv={vram_total_bytes:8,vram_used_bytes:2,vram_free_bytes:6};
  const wd={dedicated_total_bytes:10,dedicated_used_bytes:6,dedicated_free_bytes:4,shared_used_bytes:3};
  function memory(fields){
    const [g]=gpuView([card(fields)]).devices;
    return [g.memory_source,g.total,g.used,g.free];
  }
  assert.deepEqual(memory({...wd,...nv}),["NVML",8,2,6]);
  assert.deepEqual(memory(wd),["WDDM",10,6,4]);
  for (const invalid of [null,-1,Infinity,NaN,true,"2",9,2.5]){
    assert.deepEqual(memory({...wd,...nv,vram_used_bytes:invalid}),["WDDM",10,6,4]);
  }
  assert.deepEqual(memory({...nv,vram_used_bytes:7,...wd}),["WDDM",10,6,4]);
  assert.deepEqual(memory({...wd,...nv,vram_free_bytes:9}),["WDDM",10,6,4]);
  assert.deepEqual(memory({vram_total_bytes:8,dedicated_used_bytes:6}),["unknown",null,null,null]);
  assert.deepEqual(memory({...nv,vram_used_bytes:0,vram_free_bytes:8}),["NVML",8,0,8]);
  const [g]=gpuView([card({...wd,...nv})]).devices;
  assert.deepEqual([g.dedicated,g.shared],[6,3]);
});
