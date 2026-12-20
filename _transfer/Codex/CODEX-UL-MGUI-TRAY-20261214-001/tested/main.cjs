"use strict";
const { app, Menu, Tray, nativeImage } = require("electron");
const { createShell } = require("./tray.cjs");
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
if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  const shell = createShell({app, Menu, Tray, nativeImage});
  let worker;
  app.whenReady().then(async () => {
    Menu.setApplicationMenu(null);
    const profile=app.getPath("userData");
    worker=createWorker(process.resourcesPath,profile);
    app.once("before-quit", () => worker.close());
    await createWindow({setupStore:createDraftStore(profile), worker, shell});
  }).catch(error => {
    shell.dispose();
    worker?.close();
    console.error("Desktop window initialization failed:", error.name);
    app.exit(1);
  });
  app.on("window-all-closed", () => app.quit());
}
