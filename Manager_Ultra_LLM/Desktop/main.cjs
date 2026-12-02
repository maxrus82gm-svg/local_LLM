"use strict";
const { app, Menu } = require("electron");
const { createWindow } = require("./window.cjs");
const { createDraftStore } = require("./setup-draft.cjs");

// This shell owns only its own setup draft, no Manager service or model process.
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
    window = await createWindow({setupStore:createDraftStore(app.getPath("userData"))});
    window.on("closed", () => { window = null; });
  }).catch(error => {
    console.error("Desktop window initialization failed:", error.name);
    app.exit(1);
  });
  app.on("window-all-closed", () => app.quit());
}
