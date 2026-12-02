"use strict";
// MGUI-03A, draft only. This is not a live_manager.py configuration.
// Main process owns the fixed profile location; renderer never provides it.
const fs=require("node:fs");
const path=require("node:path");
const crypto=require("node:crypto");
const KEYS=["manager_id","display_name","colibri_root","models_root"];
const MAX_BYTES=16384;
function keysMatch(value,keys){
  return value!==null&&typeof value==="object"&&!Array.isArray(value)&&
    Object.keys(value).length===keys.length&&keys.every(k=>Object.hasOwn(value,k));
}
function root(value){
  if(typeof value!=="string"||value.length>1024||value!==value.trim()||
     !/^[A-Za-z]:[\\/]/.test(value)||/[\x00-\x1f<>:"|?*]/.test(value.slice(2))||
     value.split(/[\\/]/).some(s=>s==="."||s===".."||/[. ]$/.test(s)))return false;
  return true;
}
function validateDraft(draft){
  if(!keysMatch(draft,KEYS))throw Error("invalid_fields");
  if(typeof draft.manager_id!=="string"||!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(draft.manager_id))
    throw Error("invalid_manager_id");
  if(typeof draft.display_name!=="string"||!draft.display_name.trim()||
     [...draft.display_name.trim()].length>80||/[\x00-\x1f]/.test(draft.display_name))
    throw Error("invalid_display_name");
  if(!root(draft.colibri_root))throw Error("invalid_colibri_root");
  if(!root(draft.models_root))throw Error("invalid_models_root");
  return {manager_id:draft.manager_id,display_name:draft.display_name.trim(),
    colibri_root:draft.colibri_root,models_root:draft.models_root};
}
function createDraftStore(profileRoot){
  if(typeof profileRoot!=="string"||!path.isAbsolute(profileRoot))throw Error("invalid_profile_root");
  const dir=path.join(profileRoot,"mgui-setup-v1");
  const file=path.join(dir,"draft.json");
  function directory(p,optional=false){
    try{
      const info=fs.lstatSync(p);
      if(!info.isDirectory()||info.isSymbolicLink())throw Error("unsafe_profile");
      return true;
    }catch(error){if(optional&&error.code==="ENOENT")return false;throw error;}
  }
  function read(){
    if(!directory(profileRoot,true))return {state:"unconfigured",draft:null};
    if(!directory(dir,true))return {state:"unconfigured",draft:null};
    let info;
    try{info=fs.lstatSync(file);}catch(error){
      if(error.code==="ENOENT")return {state:"unconfigured",draft:null};throw error;
    }
    if(!info.isFile()||info.isSymbolicLink()||info.nlink!==1||info.size>MAX_BYTES)throw Error("unsafe_draft");
    const bytes=fs.readFileSync(file);
    if(bytes.length>MAX_BYTES)throw Error("unsafe_draft");
    const value=JSON.parse(bytes.toString("utf8"));
    if(!keysMatch(value,["schema_version","draft"])||value.schema_version!==1)throw Error("invalid_schema");
    return {state:"draft",draft:validateDraft(value.draft)};
  }
  function save(draft){
    const checked=validateDraft(draft);
    // Refuse to overwrite corrupt/unsupported or linked profiles.
    read();
    if(!directory(profileRoot,true))fs.mkdirSync(profileRoot,{mode:0o700});
    directory(profileRoot);
    if(!directory(dir,true))fs.mkdirSync(dir,{mode:0o700});
    directory(dir);
    const temporary=path.join(dir,"draft-"+crypto.randomUUID()+".tmp");
    const bytes=JSON.stringify({schema_version:1,draft:checked},null,2)+"\n";
    if(Buffer.byteLength(bytes)>MAX_BYTES)throw Error("unsafe_draft");
    let fd,owned=false;
    try{
      fd=fs.openSync(temporary,"wx",0o600);owned=true;
      fs.writeFileSync(fd,bytes,"utf8");fs.fsyncSync(fd);
      fs.closeSync(fd);fd=undefined;
      fs.renameSync(temporary,file);
    }finally{
      if(fd!==undefined)fs.closeSync(fd);
      if(owned)try{fs.unlinkSync(temporary);}catch(error){if(error.code!=="ENOENT")throw error;}
    }
    return read();
  }
  return Object.freeze({read,save});
}
module.exports={validateDraft,createDraftStore,isDraftRoot:root};
