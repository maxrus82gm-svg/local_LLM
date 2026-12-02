"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const path=require("node:path").win32;
const {inspectSelectedFolder,selectSetupFolder}=require("../setup-folders.cjs");
const chosen="C:\\synthetic\\Colibri";
const dir={isDirectory:()=>true,isFile:()=>false,isSymbolicLink:()=>false};
const file={isDirectory:()=>false,isFile:()=>true,isSymbolicLink:()=>false};
const link={isDirectory:()=>true,isFile:()=>false,isSymbolicLink:()=>true};
function fixture(){
  const nodes=new Map([["C:\\",dir],["C:\\synthetic",dir],[chosen,dir],
    [path.join(chosen,"c"),dir],[path.join(chosen,"c","coli"),file],
    [path.join(chosen,"c","openai_server.py"),file],[path.join(chosen,"c","version.py"),file],
    [path.join(chosen,"ULTRA-CONTROL.py"),file]]);
  const calls=[];
  const io={
    async lstat(p){calls.push(["stat",p]);if(!nodes.has(p))throw Object.assign(Error("private path"),{code:"ENOENT"});return nodes.get(p);},
    async opendir(p){calls.push(["open",p]);return {async close(){calls.push(["close",p]);}};}
  };
  return {nodes,calls,io};
}
test("models checks only selected directory and ancestors, closes handle, no scan",async()=>{
  const {io,calls}=fixture();
  assert.equal(await inspectSelectedFolder("models_root",chosen,io),"folder_accessible");
  assert.deepEqual(calls,[["stat","C:\\"],["stat","C:\\synthetic"],["stat",chosen],["open",chosen],["close",chosen]]);
});
test("Colibri markers match existing runner structure; no contents read",async()=>{
  const {io,calls}=fixture();
  assert.equal(await inspectSelectedFolder("colibri_root",chosen,io),"colibri_layout_present");
  assert.equal(calls.filter(([op])=>op==="open").length,1);
  for(const name of ["c\\coli","c\\openai_server.py","c\\version.py","ULTRA-CONTROL.py"])
    assert.ok(calls.some(([op,p])=>op==="stat"&&p===path.join(chosen,name)));
});
test("each missing Colibri marker fails layout evidence",async()=>{
  for(const marker of ["c","c\\coli","c\\openai_server.py","c\\version.py","ULTRA-CONTROL.py"]){
    const {io,nodes}=fixture();nodes.delete(path.join(chosen,marker));
    assert.equal(await inspectSelectedFolder("colibri_root",chosen,io),"colibri_layout_missing");
  }
});
test("wrong marker file type does not pass",async()=>{
  const {io,nodes}=fixture();nodes.set(path.join(chosen,"c","coli"),dir);
  assert.equal(await inspectSelectedFolder("colibri_root",chosen,io),"colibri_layout_missing");
});
test("missing and non-directory selections are distinguished",async()=>{
  const {io,nodes}=fixture();nodes.delete(chosen);
  assert.equal(await inspectSelectedFolder("models_root",chosen,io),"folder_unavailable");
  nodes.set(chosen,file);
  assert.equal(await inspectSelectedFolder("models_root",chosen,io),"not_directory");
});
test("access failure is sanitized",async()=>{
  const {io}=fixture();io.opendir=async()=>{throw Error("private file system detail");};
  assert.equal(await inspectSelectedFolder("models_root",chosen,io),"folder_unavailable");
});
test("linked ancestor or Colibri marker fails closed",async()=>{
  for(const target of ["C:\\synthetic",chosen,path.join(chosen,"c"),path.join(chosen,"c","version.py")]){
    const {io,nodes,calls}=fixture();nodes.set(target,link);
    assert.equal(await inspectSelectedFolder("colibri_root",chosen,io),"linked_path");
    if(target==="C:\\synthetic")assert.ok(!calls.some(([,p])=>p===chosen));
  }
});
test("reject UNC, traversal, device aliases and relative paths before I/O",async()=>{
  const {io,calls}=fixture();
  for(const p of ["","relative","C:relative","\\\\server\\share","\\\\?\\C:\\path","C:\\a\\..\\b","C:\\NUL","C:\\con.txt","C:\\COM¹"])
    assert.equal(await inspectSelectedFolder("models_root",p,io),"invalid_path",p);
  assert.deepEqual(calls,[]);
});
test("unknown kind never opens chooser",async()=>{
  let called=false;
  await assert.rejects(selectSetupFolder("other",async()=>{called=true;}),/invalid_folder_kind/);
  assert.equal(called,false);
});
test("cancel does not inspect even if a path is present",async()=>{
  let called=false;
  const result=await selectSetupFolder("models_root",async()=>({canceled:true,filePaths:[chosen]}),async()=>{called=true;});
  assert.deepEqual(result,{state:"cancelled"});assert.equal(called,false);
});
test("invalid chooser output never triggers inspection",async()=>{
  for(const value of [null,{canceled:false,filePaths:[]},{canceled:false,filePaths:[chosen,chosen]},
    {canceled:false,filePaths:["\\\\server\\share"]},{filePaths:[chosen]}]){
    let called=false;
    assert.deepEqual(await selectSetupFolder("models_root",async()=>value,async()=>{called=true;}),{state:"error",reason:"invalid_path"});
    assert.equal(called,false);
  }
});
test("selected path comes only from chooser; explicit failure remains visible",async()=>{
  const {io}=fixture();
  assert.deepEqual(await selectSetupFolder("colibri_root",async kind=>{
    assert.equal(kind,"colibri_root");return {canceled:false,filePaths:[chosen]};
  },(kind,p)=>inspectSelectedFolder(kind,p,io)),{state:"selected",path:chosen,check:"colibri_layout_present"});
  assert.deepEqual(await selectSetupFolder("models_root",async()=>({canceled:false,filePaths:[chosen]}),async()=>"folder_unavailable"),{state:"selected",path:chosen,check:"folder_unavailable"});
});
test("dialog and inspection errors return fixed safe reason",async()=>{
  const reject=async()=>{throw Error("secret/path");};
  assert.deepEqual(await selectSetupFolder("models_root",reject),{state:"error",reason:"folder_unavailable"});
  assert.deepEqual(await selectSetupFolder("models_root",async()=>({canceled:false,filePaths:[chosen]}),reject),{state:"error",reason:"folder_unavailable"});
});
