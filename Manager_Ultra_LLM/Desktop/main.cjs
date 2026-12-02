"use strict";
const { app, Menu } = require("electron");
const { createWindow } = require("./window.cjs");

// This shell owns no Manager service, network connection or model process.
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
    window = await createWindow();
    window.on("closed", () => { window = null; });
  }).catch(error => {
    console.error("Desktop window initialization failed:", error.name);
    app.exit(1);
  });
  app.on("window-all-closed", () => app.quit());
}
