"use strict";
// MGUI-02b: fixed read-only local HTTPS endpoint. Provisioning is a separate,
// owner-controlled step. No renderer access to profile, token, CA or URL.
const https=require("node:https");
const {X509Certificate}=require("node:crypto");
const {TextDecoder}=require("node:util");
const {projectManager}=require("./observation.cjs");
const ID=/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/;
const ENDPOINT=/^https:\/\/(\[[0-9a-f:]+\]|[0-9.]+):([1-9][0-9]{0,4})\/?$/;
const LIMIT=256*1024;
class SnapshotError extends Error {
  constructor(code){super(code);this.name="SnapshotError";this.code=code;}
}
function createSnapshotReader(profile,{timeoutMs=6000,ownedHost=null,hardwareOnly=false}={}){
  const bad=()=>{throw new SnapshotError("invalid_profile");};
  if(!profile||typeof profile!=="object"||Array.isArray(profile)||
      Object.keys(profile).sort().join(",")!=="ca,client_id,endpoint,manager_id,token"||
      typeof profile.manager_id!=="string"||!ID.test(profile.manager_id)||
      typeof profile.client_id!=="string"||!ID.test(profile.client_id)||
      typeof profile.endpoint!=="string")bad();
  const match=ENDPOINT.exec(profile.endpoint),port=match?Number(match[2]):0;
  const host=match?.[1].replace(/^\[|\]$/g,"");
  if(!host||!require("node:net").isIP(host)||host!==(ownedHost??"127.0.0.1"))bad();
  if(port<1024||port>65535||!Number.isSafeInteger(timeoutMs)||timeoutMs<100||timeoutMs>15000||
      typeof profile.token!=="string"||!/^[A-Za-z0-9._~-]{32,249}$/.test(profile.token)||
      typeof profile.ca!=="string"||profile.ca.length>16384||
      !/^\s*-----BEGIN CERTIFICATE-----[A-Za-z0-9+/=\r\n]+-----END CERTIFICATE-----\s*$/.test(profile.ca))bad();
  try{new X509Certificate(profile.ca);}catch(_){bad();}
  const identity=Object.freeze({manager_id:profile.manager_id,client_id:profile.client_id});
  const ca=profile.ca,token=profile.token;
  return ()=>new Promise((resolve,reject)=>{
    let request,timer,settled=false;
    const finish=(code,result)=>{
      if(settled)return;
      settled=true;clearTimeout(timer);
      if(code){request?.destroy();reject(new SnapshotError(code));}
      else resolve(result);
    };
    timer=setTimeout(()=>finish("timeout"),timeoutMs);
    try{
      request=https.request({hostname:host,port,path:hardwareOnly?"/v1/snapshot/hardware":"/v1/snapshot",method:"GET",
        agent:false,ca,rejectUnauthorized:true,minVersion:"TLSv1.2",allowPartialTrustChain:ownedHost!==null,
        checkServerIdentity:(name,cert)=>{
          const error=require("node:tls").checkServerIdentity(host,cert);
          if(error)return error;
          if(ownedHost!==null&&!new X509Certificate(ca).raw.equals(cert.raw))return Error("TLS identity");
        },
        headers:{Accept:"application/json","Accept-Encoding":"identity",Authorization:"Bearer "+token}},
      response=>{
        response.once("error",()=>finish("transport"));
        response.once("aborted",()=>finish("transport"));
        response.once("close",()=>{if(!response.complete)finish("transport");});
        if(response.statusCode!==200){
          const code=response.statusCode===401?"unauthorized":response.statusCode===403?"denied":
            response.statusCode===503?"unavailable":"http_status";
          finish(code);return;
        }
        const type=response.headers["content-type"],encoding=response.headers["content-encoding"];
        if(typeof type!=="string"||type.split(";")[0].trim().toLowerCase()!=="application/json"||
          (encoding!==undefined&&encoding!=="identity")){finish("bad_payload");return;}
        const length=response.headers["content-length"];
        if(length!==undefined&&(!/^[0-9]+$/.test(length)||Number(length)>LIMIT)){
          finish("body_limit");return;
        }
        const chunks=[];let bytes=0;
        response.on("data",chunk=>{
          if(settled)return;
          bytes+=chunk.length;
          if(bytes>LIMIT){finish("body_limit");return;}
          chunks.push(chunk);
        });
        response.on("end",()=>{
          if(settled)return;
          if(!response.complete||(length!==undefined&&bytes!==Number(length))){finish("transport");return;}
          let snapshot;
          try{snapshot=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(Buffer.concat(chunks)));}
          catch(_){finish("bad_payload");return;}
          if(!snapshot||typeof snapshot.memory!=="object"||snapshot.memory===null||Array.isArray(snapshot.memory)||
              !projectManager(snapshot,identity)){finish("identity_or_contract");return;}
          finish(null,{snapshot,identity});
        });
      });
      request.once("error",error=>{
        const code=String(error?.code||"");
        finish(/CERT|TLS|SSL|SELF_SIGNED|UNABLE_TO_VERIFY|DEPTH_ZERO/.test(code)?"tls":"transport");
      });
      request.end();
    }catch(_){finish("transport");}
  });
}
module.exports={createSnapshotReader,SnapshotError};
