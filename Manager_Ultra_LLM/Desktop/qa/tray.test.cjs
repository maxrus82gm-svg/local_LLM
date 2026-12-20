"use strict";
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {EventEmitter} = require("node:events");
const {createShell, describeCore} = require("../tray.cjs");

const running = {state:"running", pid:58, instance:"own", configured:true};
function desktop(fault = "") {
  const app = new EventEmitter(), icons = [], menus = [];
  let quits = 0;
  app.quit = () => { quits++; app.emit("before-quit"); };
  class Tray extends EventEmitter {
    constructor() {
      super();
      if (fault === "create") throw Error("unavailable");
      icons.push(this);
    }
    isDestroyed() { return this.dead === true; }
    destroy() { this.dead = true; }
    setToolTip(text) {
      if (this.broken) throw Error("lost");
      this.tip = text;
    }
    setContextMenu(menu) {
      if (fault === "menu") throw Error("menu");
      this.menu = menu;
    }
  }
  const Menu = {buildFromTemplate(items) {
    menus.push(items);
    return {items,getMenuItemById:id=>items.find(row=>row.id === id)};
  }};
  const nativeImage = {createFromPath:file=>{
    assert.match(file, /neuropolis\.ico$/);
    return {isEmpty:()=>fault === "image"};
  }};
  const shell = createShell({app, Tray, Menu, nativeImage});
  const win = Object.assign(new EventEmitter(), {
    webContents:new EventEmitter(), visible:true, minimized:false, maximized:false,
    focused:0, skip:false, isDestroyed(){ return false; },
    setTitle(value){ this.title = value; },
    isVisible(){ return this.visible; },
    isMinimized(){ return this.minimized; },
    isMaximized(){ return this.maximized; },
    maximize(){ this.maximized = true; this.emit("maximize"); },
    restore(){ this.minimized = false; },
    show(){ this.visible = true; },
    focus(){ this.focused++; },
    hide(){ this.visible = false; },
    setSkipTaskbar(value){ this.skip = value; },
    close(){
      let veto = false;
      this.emit("close",{preventDefault(){ veto = true; }});
      return veto;
    }
  });
  for (let i=0; i<10; i++) app.emit("second-instance");
  assert.equal(icons.length,0);
  shell.bind(win);
  const select = label => icons[0].menu.items.find(row=>row.label === label).click();
  return {app,win,icons,menus,shell,select,quits:()=>quits};
}

test("single icon, listeners and window across early, visible and hidden activations", () => {
  const {app,win,icons,menus,shell,select,quits} = desktop();
  app.emit("second-instance");
  assert.equal(win.focused,1);
  win.maximize();
  for (let i=0; i<12; ++i) {
    if (i%2) {
      win.minimized = true;
      win.maximized = false;
      win.emit("minimize");
    } else assert.equal(win.close(),true);
    assert.ok(win.skip && !win.visible);
    if (i%3===0) select("Открыть");
    else if (i%3===1) icons[0].emit("double-click");
    else app.emit("second-instance");
    assert.ok(win.visible && !win.skip && !win.minimized && win.maximized);
    shell.update(i%2 ? running : null);
  }
  assert.equal(icons.length,1); assert.equal(menus.length,1);
  for (const [source,event] of [[app,"second-instance"], [icons[0],"double-click"],
      [win,"close"], [win,"minimize"], [win.webContents,"before-input-event"]]) {
    assert.equal(source.listenerCount(event),1);
  }
  assert.equal(win.focused,13);
  assert.equal(quits(),0);
  select("Скрыть");
  assert.ok(!win.visible && win.skip);
  select("Выйти из оболочки");
  assert.equal(quits(),1); assert.ok(icons[0].dead);
  assert.equal(win.close(),false);
  app.emit("second-instance");
  assert.equal(win.visible,false);
});

test("status uses only a confirmed profile state and reports transport loss", () => {
  const {icons,shell} = desktop();
  try {
    for (const [data,expected] of [
      [null,/не подтверждено/], [{manager:{state:"running"}},/не подтверждено/],
      [{configured:false,state:"stopped"}, /не настроено/],
      [{configured:true,state:"stopped"}, /остановлено/],
      [running,/Ядро работает$/],
      [{...running,transportError:"private detail"},/связь не подтверждена/],
      [{...running,error:"private detail"},/не подтверждено/],
      [{...running,pid:null},/не подтверждено/],
      [{...running,state:"draining"},/завершает запросы/],
      [{...running,state:"unknown"},/не подтверждено/]
    ]) {
      shell.update(data);
      const icon = icons[0];
      assert.match(icon.tip, /Оболочка работает/);
      assert.match(icon.tip,expected);
      assert.match(icon.menu.getMenuItemById("core-state").label,expected);
      assert.doesNotMatch(icon.tip,/private detail/);
      assert.ok(icon.menu.items.some(i=>i.enabled===false && /останется работать/.test(i.label)));
    }
  } finally { shell.dispose(); }
});

test("a hidden minimized shell is shown before native restoration", () => {
  const {win,icons,shell} = desktop();
  win.minimized = true;
  win.emit("minimize");
  assert.equal(win.visible,false);
  win.restore = function() {
    assert.equal(this.visible,true);
    this.minimized=false;
  };
  icons[0].emit("double-click");
  assert.ok(win.visible && !win.minimized && win.focused===1);
  shell.dispose();
});

test("stale data expires, a fresh observation supersedes the earlier deadline", t => {
  t.mock.timers.enable({apis:["setTimeout"]});
  const {icons,shell} = desktop();
  shell.update(running);
  t.mock.timers.tick(10000);
  shell.update(running);
  t.mock.timers.tick(2500);
  assert.match(icons[0].tip,/Ядро работает/);
  t.mock.timers.tick(9500);
  assert.match(icons[0].tip,/не подтверждено/);
  shell.dispose();
});

for (const fault of ["image","create","menu"]) {
  test("native taskbar, close and explicit exit still work without tray: "+fault, () => {
    const {app,icons,win,quits} = desktop(fault);
    assert.match(win.title,/трей недоступен/);
    win.minimized=true;
    win.emit("minimize");
    assert.equal(win.skip,false);
    app.emit("second-instance");
    assert.ok(win.visible && !win.minimized);
    assert.equal(win.close(),false);
    assert.ok(icons.every(icon=>icon.dead));
    const key={type:"keyDown",code:"KeyQ",control:true};
    win.webContents.emit("before-input-event",{}, {...key,alt:true});
    assert.equal(quits(),0);
    win.webContents.emit("before-input-event",{preventDefault(){}},key);
    assert.equal(quits(),1);
  });
}
for (const mode of ["lost","exception"]) {
  test("restore hidden window when tray is lost: "+mode, () => {
    const {win,icons,shell} = desktop();
    win.close();
    if(mode==="lost") icons[0].destroy();
    else icons[0].broken=true;
    shell.update(running);
    assert.ok(win.visible && !win.skip && icons[0].dead);
    assert.equal(win.close(),false);
    shell.dispose();
  });
}

test("Windows session shutdown is never vetoed", () => {
  const {win,icons,shell} = desktop();
  shell.update(running);
  win.emit("query-session-end", {preventDefault:()=>assert.fail("blocked session")});
  win.emit("session-end");
  assert.equal(win.close(),false);
  assert.ok(icons[0].dead);
});
