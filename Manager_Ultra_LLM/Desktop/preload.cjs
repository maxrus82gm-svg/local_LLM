"use strict";
const {contextBridge,ipcRenderer}=require("electron");
contextBridge.exposeInMainWorld("managerCore",Object.freeze({
  command:request=>ipcRenderer.invoke("mgui:core",request)
}));
contextBridge.exposeInMainWorld("managerObservation",Object.freeze({
  read:()=>ipcRenderer.invoke("mgui:read-observation")
}));
contextBridge.exposeInMainWorld("managerSetup",Object.freeze({
  read:()=>ipcRenderer.invoke("mgui:setup-read"),
  save:draft=>ipcRenderer.invoke("mgui:setup-save",draft),
  pickFolder:kind=>ipcRenderer.invoke("mgui:setup-pick-folder",kind)
}));
