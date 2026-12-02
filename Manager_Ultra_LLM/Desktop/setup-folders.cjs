"use strict";
// MGUI-03A.2: inspect only a directory explicitly returned by the native chooser.
// No recursive scan, file content, process launch, model import or core configuration.
const fs=require("node:fs");
const winPath=require("node:path").win32;
const {isDraftRoot}=require("./setup-draft.cjs");
const KINDS=new Set(["colibri_root","models_root"]);
const MARKERS=["c\\coli","c\\openai_server.py","c\\version.py","ULTRA-CONTROL.py"];
const CHECKS=new Set(["folder_accessible","colibri_layout_present","colibri_layout_missing",
  "folder_unavailable","linked_path","not_directory","invalid_path"]);
function validSelection(value){
  if(!isDraftRoot(value))return false;
  // Reject DOS device aliases before touching the filesystem.
  return !value.slice(2).split(/[\\/]/).some(s=>/^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)/i.test(s));
}
function requireKind(kind){
  if(!KINDS.has(kind))throw Error("invalid_folder_kind");
}
async function inspectSelectedFolder(kind,selected,io=fs.promises){
  requireKind(kind);
  if(!validSelection(selected))return "invalid_path";
  const normalized=winPath.normalize(selected);
  const drive=winPath.parse(normalized).root;
  const segments=normalized.slice(drive.length).split("\\").filter(Boolean);
  async function checkDirectory(p){
    const info=await io.lstat(p);
    if(info.isSymbolicLink())return "linked_path";
    if(!info.isDirectory())return "not_directory";
    return null;
  }
  try{
    // Reject junctions/symlinks in selected path, including ancestors.
    let cursor=drive;
    let problem=await checkDirectory(cursor);
    if(problem)return problem;
    for(const segment of segments){
      cursor=winPath.join(cursor,segment);
      problem=await checkDirectory(cursor);
      if(problem)return problem;
    }
    // Real directory open/close, without reading entries.
    const handle=await io.opendir(normalized);
    await handle.close();
    if(kind==="models_root")return "folder_accessible";
    try{
      problem=await checkDirectory(winPath.join(normalized,"c"));
      if(problem==="linked_path")return problem;
      if(problem)return "colibri_layout_missing";
      for(const marker of MARKERS){
        const info=await io.lstat(winPath.join(normalized,marker));
        if(info.isSymbolicLink())return "linked_path";
        if(!info.isFile())return "colibri_layout_missing";
      }
    }catch(error){
      if(["ENOENT","ENOTDIR"].includes(error?.code))return "colibri_layout_missing";
      return "folder_unavailable";
    }
    return "colibri_layout_present";
  }catch(_){return "folder_unavailable";}
}
async function selectSetupFolder(kind,choose,inspect=inspectSelectedFolder){
  requireKind(kind);
  try{
    const result=await choose(kind);
    if(result?.canceled===true)return {state:"cancelled"};
    if(result?.canceled!==false||!Array.isArray(result.filePaths)||result.filePaths.length!==1||
       !validSelection(result.filePaths[0]))return {state:"error",reason:"invalid_path"};
    const selected=result.filePaths[0];
    const check=await inspect(kind,selected);
    if(!CHECKS.has(check))return {state:"error",reason:"folder_unavailable"};
    return {state:"selected",path:selected,check};
  }catch(_){return {state:"error",reason:"folder_unavailable"};}
}
module.exports={inspectSelectedFolder,selectSetupFolder};
