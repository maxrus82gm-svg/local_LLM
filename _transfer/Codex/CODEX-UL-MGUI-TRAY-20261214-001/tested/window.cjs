"use strict";
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { BrowserWindow, screen, session, ipcMain, dialog } = require("electron");
const {readLocalHardware,projectManager}=require("./observation.cjs");
const {createSnapshotReader}=require("./snapshot-transport.cjs");
const {selectSetupFolder}=require("./setup-folders.cjs");
const nativeFolderPicker=(owner,kind)=>dialog.showOpenDialog(owner,{
  title:kind==="colibri_root"?"Выберите каталог Colibri":"Выберите каталог моделей",
  properties:["openDirectory","dontAddToRecent"]
});

async function createWindow({localReader=readLocalHardware,managerReader=null,managerProfile=null,setupStore=null,folderPicker=nativeFolderPicker,worker=null,shell=null}={}) {
  if(worker&&(managerReader||managerProfile))throw Error("Ambiguous observation source");
  if(managerProfile!==null){
    if(managerReader!==null)throw Error("Ambiguous observation source");
    managerReader=createSnapshotReader(managerProfile);
  }
  const ui = path.join(__dirname, "ui");
  const entry = path.join(ui, "index.html");
  const allowed = new Set(["index.html", "manager.css", "manager.js"]
    .map(name => pathToFileURL(path.join(ui, name)).href));
  // Ephemeral partition, no access to the existing Manager/Client profile.
  const isolated = session.fromPartition("neuropolis-manager-desktop-ui");
  isolated.setPermissionRequestHandler((_contents, _permission, done) => done(false));
  isolated.setPermissionCheckHandler(() => false);
  isolated.webRequest.onBeforeRequest((details, done) => {
    done({ cancel: !allowed.has(details.url) });
  });
  const area = screen.getPrimaryDisplay().workAreaSize;
  const win = new BrowserWindow({
    title: "Нейрополис — Manager",
    width: Math.min(1320, area.width),
    height: Math.min(860, area.height),
    minWidth: Math.min(720, area.width),
    minHeight: Math.min(480, area.height),
    show: false,
    frame: true,
    resizable: true,
    maximizable: true,
    minimizable: true,
    autoHideMenuBar: true,
    backgroundColor: "#0c1017",
    icon: path.join(__dirname, "neuropolis.ico"),
    webPreferences: {
      session: isolated,
      preload: path.join(__dirname,"preload.cjs"),
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
      webSecurity: true,
      allowRunningInsecureContent: false,
      webviewTag: false,
      devTools: false,
      spellcheck: false
    }
  });
  win.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  win.webContents.on("will-navigate", event => event.preventDefault());
  win.webContents.on("will-redirect", event => event.preventDefault());
  win.webContents.on("will-attach-webview", event => event.preventDefault());
  // Observation is read-only. Only explicit, authorized commands mutate the private profile.
  let pending=null, revision=0;
  const channel="mgui:read-observation";
  const read=async(event,...args)=>{
    if(args.length||event.sender!==win.webContents||!event.senderFrame||
        event.senderFrame!==win.webContents.mainFrame||
        event.senderFrame.url!==pathToFileURL(entry).href)throw Error("Observation denied");
    if(!pending){
      pending=(async()=>{
        const local=worker?null:await Promise.resolve().then(localReader).catch(()=>({cpu:null,ram:null}));
        let manager=null;
        if(managerReader){
          try{
            const value=await managerReader();
            manager=projectManager(value?.snapshot,value?.identity);
          }catch(_){}
        }
        // Local reader is internal; no private fields passed to renderer.
        const epoch=revision;
        let remote={manager};
        if(worker){
          try{remote=await worker.observe();}
          finally{if(epoch===revision)shell?.update(remote?.core);}
        }
        return {local:{cpu:local?.cpu??null,ram:local?.ram??null},...remote};
      })().finally(()=>{pending=null;});
    }
    return pending;
  };
  ipcMain.handle(channel,read);
  const setupChannels=["mgui:setup-read","mgui:setup-save","mgui:setup-pick-folder"];
  let folderPending=false;
  function authorize(event){
    if(event.sender!==win.webContents||!event.senderFrame||
       event.senderFrame!==win.webContents.mainFrame||
       event.senderFrame.url!==pathToFileURL(entry).href)throw Error("Setup denied");
  }
  ipcMain.handle(setupChannels[0],(event,...args)=>{
    authorize(event);if(args.length)throw Error("Setup denied");
    if(!setupStore)return {state:"unavailable",draft:null};
    try{return setupStore.read();}catch(_){return {state:"error",draft:null};}
  });
  ipcMain.handle(setupChannels[1],(event,...args)=>{
    authorize(event);if(args.length!==1||!setupStore)throw Error("Setup denied");
    try{return setupStore.save(args[0]);}catch(error){
      // Never return paths, raw I/O errors or file contents.
      const allowed=new Set(["invalid_fields","invalid_manager_id","invalid_display_name","invalid_colibri_root","invalid_models_root"]);
      return {state:"error",draft:null,reason:allowed.has(error.message)?error.message:"save_failed"};
    }
  });
  ipcMain.handle(setupChannels[2],async(event,...args)=>{
    authorize(event);
    if(args.length!==1||!setupStore||!["colibri_root","models_root"].includes(args[0]))throw Error("Setup folder denied");
    if(folderPending)return {state:"error",reason:"folder_busy"};
    folderPending=true;
    try{return await selectSetupFolder(args[0],kind=>folderPicker(win,kind));}
    finally{folderPending=false;}
  });
  ipcMain.handle("mgui:core",async(event,...args)=>{
    authorize(event);
    if(args.length!==1)throw Error("Command denied");
    if(!worker)return {unbound:true};
    const epoch=++revision;
    if(["start","stop","restart"].includes(args[0]?.op))shell?.update(null);
    let result;
    try{result=await worker.command(args[0]);}catch(_){result={error:"worker_failure"};}
    if(epoch===revision)shell?.update(result);
    return result;
  });
  win.once("closed",()=>[channel,"mgui:core",...setupChannels].forEach(c=>ipcMain.removeHandler(c)));
  try {
    await win.loadFile(entry);
    shell?.bind(win);
    win.show();
    return win;
  } catch (error) {
    if (!win.isDestroyed()) win.destroy();
    throw error;
  }
}
module.exports = { createWindow };
