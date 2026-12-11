"use strict";
// One hidden, reusable process per window. It never owns the lifetime of the core.
// Only main receives the private transport material. Never retry a mutation.
const {spawn}=require("node:child_process");
const path=require("node:path");
const {createSnapshotReader}=require("./snapshot-transport.cjs");
const {projectManager}=require("./observation.cjs");

function createWorker(resources,profile){
  const root=path.join(resources,"python");
  let child=null,closed=false,active=null,buffer="",tail=Promise.resolve(),queued=0;
  function reset(){
    const old=child;
    child=null;buffer="";
    old?.stdin.destroy();
    old?.kill(); // only our pipe worker, never the detached Manager
    if(active)active({error:"worker_unavailable"});
  }
  function connect(){
    const proc=spawn(path.join(root,"python.exe"),
      ["-I","-B",path.join(root,"core","desktop_host.py"),profile,"worker"],
      {cwd:root,windowsHide:true,stdio:["pipe","pipe","ignore"],shell:false});
    child=proc;
    const fail=()=>{if(child===proc)reset();};
    proc.once("error",fail);proc.once("close",fail);proc.stdin.on("error",fail);
    proc.stdout.setEncoding("utf8");
    proc.stdout.on("data",chunk=>{
      if(child!==proc)return;
      buffer+=chunk;
      if(buffer.length>262144||!active)return fail();
      if(!buffer.includes("\n"))return;
      try{
        const data=JSON.parse(buffer);
        if(data.v!==1)throw Error();
        buffer="";active(data);
        if(/^private_acl|^(profile_initialization|linked_path|wrong_file_type)$/.test(data.error||""))reset();
      }catch(_){fail();}
    });
  }
  function request(input){
    const line=JSON.stringify({...input,v:1})+"\n";
    if(Buffer.byteLength(line)>65536)return Promise.resolve({error:"invalid_fields"});
    if(queued>=8)return Promise.resolve({error:"action_busy"});
    queued++;
    const run=()=>new Promise(resolve=>{
      if(closed)return resolve({error:"worker_unavailable"});
      if(!child)connect();
      // Two CLI probes (12 s each), optional doctor (30 s) and CNG (20 s)
      // have separate deadlines. Leave time for profile I/O and cleanup.
      const timer=setTimeout(reset,95000);
      active=data=>{clearTimeout(timer);active=null;resolve(data);};
      child.stdin.write(line);
    });
    const answer=tail.then(run,run).finally(()=>{queued--;});
    tail=answer.catch(()=>{});
    return answer;
  }
  function visible(value){
    const result={};
    for(const key of ["state","configured","revision","instance","pending","pid","endpoint",
      "fields","certificate","proof","error","transportError"]){
      if(Object.hasOwn(value,key))result[key]=value[key];
    }
    return result;
  }
  async function observe(){
    const before=await request({op:"status"});
    let manager=null;
    if(before._transport){
      try{
        const host=new URL(before.endpoint).hostname.replace(/^\[|\]$/g,"");
        const read=createSnapshotReader(before._transport,{ownedHost:host});
        let data;
        try{data=await read();}catch(err){
          if(!["timeout","unavailable"].includes(err.code))throw err;
          data=await createSnapshotReader(before._transport,{ownedHost:host,hardwareOnly:true})();
        }
        const after=await request({op:"status"});
        if(after.state!=="running"||after.instance!==before.instance||after.revision!==before.revision)
          return {core:visible(after),manager:null};
        manager=projectManager(data.snapshot,data.identity);
      }catch(error){before.transportError=error.code||"transport";}
    }
    return {core:visible(before),manager};
  }
  return {
    observe,
    async command(input){
      if(!input||!["read","check","save","start","stop","restart"].includes(input.op))throw Error("Invalid operation");
      return visible(await request(input));
    },
    close(){closed=true;if(child)child.stdin.end();}
  };
}
module.exports={createWorker};
