"use strict";
const {contextBridge,ipcRenderer}=require("electron");
contextBridge.exposeInMainWorld("managerObservation",Object.freeze({
  read:()=>ipcRenderer.invoke("mgui:read-observation")
}));
