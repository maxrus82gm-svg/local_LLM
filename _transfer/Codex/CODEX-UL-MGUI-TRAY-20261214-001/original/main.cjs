"use strict";
const { app, Menu } = require("electron");
const { createWindow } = require("./window.cjs");
const { createDraftStore } = require("./setup-draft.cjs");

const {createWorker}=require("./core-worker.cjs");
// Explicit test profile also covers shortcut launches (which have no arguments).
if(process.env.NEUROPOLIS_DEV_PROFILE){
  const dir=process.env.NEUROPOLIS_DEV_PROFILE;
  if(!require("node:path").isAbsolute(dir))throw Error("Absolute profile required");
  app.setPath("userData",dir);
  app.setPath("sessionData",dir);
}
app.disableHardwareAcceleration();
app.commandLine.appendSwitch("disable-background-networking");
app.setAppUserModelId("org.neuropolis.manager.desktop");
let window = null;
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (!window || window.isDestroyed()) return;
    if (window.isMinimized()) window.restore();
    window.focus();
  });
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null);
    const profile=app.getPath("userData");
    const worker=createWorker(process.resourcesPath,profile);
    app.once("before-quit",()=>worker.close());
    window = await createWindow({setupStore:createDraftStore(profile),worker});
    window.on("closed", () => { window = null; });
  }).catch(error => {
    console.error("Desktop window initialization failed:", error.name);
    app.exit(1);
  });
  app.on("window-all-closed", () => app.quit());
}
