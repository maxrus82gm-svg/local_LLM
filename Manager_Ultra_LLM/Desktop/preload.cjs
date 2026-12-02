"use strict";
const {contextBridge,ipcRenderer}=require("electron");
contextBridge.exposeInMainWorld("managerObservation",Object.freeze({
  read:()=>ipcRenderer.invoke("mgui:read-observation")
}));
contextBridge.exposeInMainWorld("managerSetup",Object.freeze({
  read:()=>ipcRenderer.invoke("mgui:setup-read"),
  save:draft=>ipcRenderer.invoke("mgui:setup-save",draft)
}));
