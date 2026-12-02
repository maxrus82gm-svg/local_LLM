"use strict";
// Synthetic probe; credentials provided over stdin, never argv or stdout.
const {createSnapshotReader,SnapshotError}=require("../snapshot-transport.cjs");
const {projectManager}=require("../observation.cjs");
(async()=>{
  let input="";
  for await(const chunk of process.stdin){input+=chunk;if(input.length>32768)throw Error("fixture input limit");}
  const {profile,timeoutMs}=JSON.parse(input);
  try{
    const reader=createSnapshotReader(profile,{timeoutMs});
    const result=await reader();
    const projection=projectManager(result.snapshot,result.identity);
    if(!projection)throw Error("projection missing");
    process.stdout.write(JSON.stringify({ok:true,projection}));
  }catch(error){
    if(!(error instanceof SnapshotError))throw error;
    process.stdout.write(JSON.stringify({ok:false,error:error.code}));
  }
})().catch(()=>{process.stderr.write("Synthetic snapshot probe infrastructure failure\n");process.exitCode=1;});
