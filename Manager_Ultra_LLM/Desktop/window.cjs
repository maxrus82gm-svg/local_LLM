"use strict";
const path = require("node:path");
const { pathToFileURL } = require("node:url");
const { BrowserWindow, screen, session } = require("electron");

async function createWindow() {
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
  try {
    await win.loadFile(entry);
    win.show();
    return win;
  } catch (error) {
    if (!win.isDestroyed()) win.destroy();
    throw error;
  }
}
module.exports = { createWindow };
