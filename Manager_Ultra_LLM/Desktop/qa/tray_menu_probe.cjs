"use strict";
// Entrypoint only for the private QA copy created by tray_windows.py. No IPC,
// no injected commands and no change to the menu order, flags or real actions.
const fs = require("node:fs");
const path = require("node:path");
const {app} = require("electron");
const tray = require("./tray.cjs");
const create = tray.createShell;
const trace = path.join(process.env.NEUROPOLIS_DEV_PROFILE, "menu.jsonl");
const names = new Map([
  ["Открыть", "open"], ["Скрыть", "hide"], ["Выйти из оболочки", "quit"]
]);
tray.createShell = options => create({...options, Menu: {
  buildFromTemplate(items) {
    const wrapped = items.map(item => {
      if (!item.click) return item;
      const action = names.get(item.label);
      if (!action) throw Error("Unexpected tray action");
      return {...item, click(...args) {
        const row = {pid:process.pid, action, time:Date.now(),
          chromium:process.versions.chrome, electron:process.versions.electron,
          accessibility:app.accessibilitySupportEnabled ?? null};
        fs.appendFileSync(trace, JSON.stringify(row) + "\n", "utf8");
        return item.click.apply(this, args);
      }};
    });
    return options.Menu.buildFromTemplate(wrapped);
  }
}});
require("./main.cjs");
