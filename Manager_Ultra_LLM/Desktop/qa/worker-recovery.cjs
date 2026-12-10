"use strict";
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const [resources,home]=process.argv.slice(2).map(p=>path.resolve(p));
const {createWorker}=require(path.join(resources,"app","core-worker.cjs"));
async function run(){
  process.env.Path=path.join(process.env.SystemRoot,"System32");
  fs.mkdirSync(home);
  const missing=path.join(home,"Новый профиль");
  const worker=createWorker(resources,missing);
  try{
    assert.equal((await worker.command({op:"read"})).error,"profile_initialization");
    fs.mkdirSync(missing);
    assert.equal((await worker.command({op:"read"})).state,"stopped");
  }finally{worker.close();}
  fs.mkdirSync(path.join(home,"manager-core-v1"));
  const unsafe=createWorker(resources,home);
  try{
    const reply=await unsafe.command({op:"read"});
    assert.match(reply.error,/^private_acl/);
    assert.deepEqual(Object.keys(reply),["error"]);
    assert.deepEqual(fs.readdirSync(path.join(home,"manager-core-v1")),[]);
  }finally{unsafe.close();}
  console.log("PASS missing profile, retry, inherited ACL rejected, no private output");
}
run().catch(()=>{console.error("Worker recovery assertions failed");process.exitCode=1;});
