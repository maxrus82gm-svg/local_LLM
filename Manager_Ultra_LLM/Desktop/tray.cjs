"use strict";
const path = require("node:path");

const unknown = "Состояние ядра не подтверждено";
function describeCore(core) {
  if (!core || core.error) return unknown;
  if (core.state === "stopped" && core.configured === false) return "Ядро не настроено";
  if (core.configured !== true) return unknown;
  if (core.state === "stopped") return "Ядро остановлено";
  if (!Number.isInteger(core.pid) || core.pid <= 0 || !core.instance) return unknown;
  if (core.state === "draining") return "Ядро завершает запросы";
  if (core.state !== "running") return unknown;
  return core.transportError ? "Процесс ядра работает, связь не подтверждена" : "Ядро работает";
}

// One controller for the lifetime of the profile lock. It receives only status
// from the existing IPC handlers. It has no access to the core command channel.
function createShell({app, Tray, Menu, nativeImage}) {
  let win, tray, menu, timeout;
  let quitting = false, maximized = false;
  let status = unknown;
  const alive = () => win && !win.isDestroyed();
  const available = () => tray && !tray.isDestroyed();

  function open() {
    // During startup the first show is already pending.
    if (quitting || !alive()) return;
    if (!win.isVisible() || win.isMinimized()) {
      win.setSkipTaskbar(false);
      // Restoring a hidden normal-size HWND first can expose it without
      // activating the widget. Show first, then resolve any remaining minimize.
      win.show();
      if (win.isMinimized()) win.restore();
    }
    if (maximized && !win.isMaximized()) win.maximize();
    win.focus();
  }
  function hide() {
    if (quitting || !alive() || !available()) return;
    if (!win.isMinimized()) maximized = win.isMaximized();
    win.setSkipTaskbar(true);
    win.hide();
  }
  function releaseTray() {
    const icon = tray;
    tray = null;
    menu = null;
    if (icon && !icon.isDestroyed()) icon.destroy();
  }
  function fallback() {
    releaseTray();
    if (alive() && !quitting) {
      win.setTitle("Нейрополис Manager — трей недоступен, Ctrl+Q для выхода");
      if (!win.isVisible()) open();
    }
  }
  function quit() {
    if (!quitting) app.quit();
  }
  function dispose() {
    if (quitting) return;
    quitting = true;
    app.removeListener("second-instance", open);
    clearTimeout(timeout);
    releaseTray();
  }
  function render() {
    if (!tray) return;
    if (tray.isDestroyed()) return fallback();
    try {
      tray.setToolTip("Нейрополис Manager · Оболочка работает\n" + status);
      menu.getMenuItemById("core-state").label = status;
    } catch {
      fallback();
    }
  }
  function setStatus(value) {
    if (value === status || quitting) return;
    status = value;
    render();
  }
  function update(core) {
    if (quitting) return;
    clearTimeout(timeout);
    if (tray?.isDestroyed()) fallback();
    setStatus(describeCore(core));
    // The existing reader can be paused or the renderer can be suspended.
    // Expire the label without starting a second poller.
    if (tray && status !== unknown) timeout = setTimeout(() => setStatus(unknown), 12000);
  }
  function bind(window) {
    win = window;
    try {
      const icon = nativeImage.createFromPath(path.join(__dirname, "neuropolis.ico"));
      if (icon.isEmpty()) throw Error("Missing tray icon");
      // Electron's Windows notification host re-adds the same icon, image and
      // tooltip on TaskbarCreated. A second listener would duplicate the icon.
      tray = new Tray(icon);
      tray.on("double-click", open);
      menu = Menu.buildFromTemplate([
        {label:"Нейрополис Manager · Оболочка работает", enabled:false},
        {id:"core-state", label:status, enabled:false},
        {type:"separator"},
        {label:"Открыть", click:open},
        {label:"Скрыть", click:hide},
        {type:"separator"},
        {label:"Запущенное ядро останется работать", enabled:false},
        {label:"Выйти из оболочки", click:quit}
      ]);
      tray.setContextMenu(menu);
      render();
    } catch {
      fallback();
    }
    win.on("maximize", () => { maximized = true; });
    win.on("unmaximize", () => { if (!win.isMinimized()) maximized = false; });
    win.on("minimize", hide);
    win.on("close", event => {
      if (!quitting && available()) {
        event.preventDefault();
        hide();
      }
    });
    win.on("session-end", dispose);
    win.webContents.on("before-input-event", (event, key) => {
      if (key.type === "keyDown" && key.control && key.code === "KeyQ" &&
          !key.shift && !key.alt && !key.meta && !key.isAutoRepeat) {
        event.preventDefault();
        quit();
      }
    });
  }
  app.on("second-instance", open);
  app.once("before-quit", dispose);
  return {bind, update, dispose};
}
module.exports = {createShell, describeCore};
