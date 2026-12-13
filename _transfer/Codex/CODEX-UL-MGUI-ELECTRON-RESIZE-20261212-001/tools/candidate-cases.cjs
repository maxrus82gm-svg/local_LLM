"use strict";
// Native Electron layout. Fault injection is scoped to the freshly reloaded
// renderer of one case. Count live callbacks as well as visible state.
function auditRenderer(fault){
  const events = window.probe;
  const toggle = document.getElementById("toggle-nav");
  const shell = document.getElementById("shell");
  const models = document.getElementById("nav-models");
  const pendingFrames = new Set();
  const timers = new Set();
  const subscribers = new Set();
  const observers = new Set();
  const raf=window.requestAnimationFrame.bind(window);
  const cancel=window.cancelAnimationFrame.bind(window);
  const alarm=window.setTimeout.bind(window);
  const clear=window.clearTimeout.bind(window);
  const add=EventTarget.prototype.addEventListener;
  const remove=EventTarget.prototype.removeEventListener;
  const Observer=window.MutationObserver;
  const loseMenu=()=>{
    shell.classList.add("collapsed");
    toggle.setAttribute("aria-expanded","false");
    events.stamp("injected-close");
    if(fault==="glitch"){
      shell.classList.remove("collapsed");
      toggle.setAttribute("aria-expanded","true");
      events.stamp("injected-reopen");
    }
  };
  if(fault==="broken-toggle" || fault==="broken-navigation"){
    (fault==="broken-toggle"?toggle:models).addEventListener("click",event=>{
      events.stamp("blocked-click");
      event.stopImmediatePropagation();
    },{capture:true,once:true});
  }
  if(fault==="close" || fault==="glitch"){
    toggle.addEventListener("click",()=>alarm(loseMenu,24),{once:true});
  }
  let requests=0;
  window.requestAnimationFrame=callback=>{
    ++requests;
    if(fault==="frame-reset" && requests===2){
      // The first sample has now been consumed and the runner requests frame two.
      queueMicrotask(()=>{
        events.stamp("injected-resize-notification");
        window.dispatchEvent(new Event("resize"));
      });
    }
    const token=raf(time=>{
      pendingFrames.delete(token);
      events.stamp("animation-frame");
      callback(time);
    });
    pendingFrames.add(token);
    return token;
  };
  window.cancelAnimationFrame=token=>{pendingFrames.delete(token);cancel(token);};
  window.setTimeout=(callback,ms,...args)=>{
    const token=alarm(()=>{timers.delete(token);callback(...args);},ms);
    timers.add(token);
    return token;
  };
  window.clearTimeout=token=>{timers.delete(token);clear(token);};
  const watch=(obj,type)=>(obj===window&&type==="resize")||(obj instanceof MediaQueryList&&type==="change");
  EventTarget.prototype.addEventListener=function(type,fn,opts){
    if(watch(this,type))subscribers.add(this);
    return add.call(this,type,fn,opts);
  };
  EventTarget.prototype.removeEventListener=function(type,fn,opts){
    if(watch(this,type))subscribers.delete(this);
    return remove.call(this,type,fn,opts);
  };
  window.MutationObserver=class extends Observer{
    observe(...args){observers.add(this);return super.observe(...args);}
    disconnect(){observers.delete(this);return super.disconnect();}
  };
  events.audit=()=>({
    frames:pendingFrames.size,timers:timers.size,subscriptions:subscribers.size,
    observers:observers.size
  });
  events.stamp("audit");
}
module.exports=async({win,runCase,js,click,wait,assert,source})=>{
  const begin=source.indexOf("async function exerciseCompactMenu(");
  const end=source.indexOf("async function screenshot(",begin);
  assert.ok(begin>0 && end>begin);
  const renderer=source.slice(begin,end);
  const failures=[];
  const samples=[
    ["transition-pending",720],
    ["already-settled",720],
    ["delayed-zoom-and-size",720],
    ["repeated-width",720],
    ["frame-reset",720],
    ["boundary-759",759],
    ["boundary-760",760],
    ["boundary-761",761,"did not settle"],
    ["stuck-old-zoom",720,"did not settle"],
    ["broken-toggle",720,"did not open"],
    ["close",720,"closed before Models"],
    ["glitch",720,"closed before Models"],
    ["broken-navigation",720,"navigation did not close"]
  ];
  for(const [name,target,error] of samples){
    let audit,result;
    const row=await runCase(name,async()=>{
      await click("#nav-overview");
      assert.equal(await js("document.getElementById('page-models').hidden"),true);
      const setWidth=w=>win.setContentSize(w,520);
      const resetZoom=()=>win.webContents.setZoomFactor(1);
      const settle=()=>{resetZoom();setWidth(target);};
      if(name==="already-settled"||name==="transition-pending"){
        resetZoom();
        await wait(100);
        assert.equal(await js("innerWidth"),800);
      }
      if(name==="already-settled"||name==="frame-reset"){
        if(name==="already-settled")setWidth(target);
        else settle();
        await wait(100);
      }
      await js("("+auditRenderer.toString()+")("+JSON.stringify(name)+")");
      if(name==="repeated-width")resetZoom();
      if(!["transition-pending","already-settled","frame-reset","stuck-old-zoom",
          "repeated-width","delayed-zoom-and-size"].includes(name))settle();
      const evaluated=js("(async()=>{probe.stamp('checking');try{return {value:await ("+
        renderer+")("+target+")}}catch(error){return {error:error.message}}finally{probe.stamp('settled')}})()");
      if(name==="transition-pending"){await wait(70);setWidth(target);}
      if(name==="delayed-zoom-and-size"){await wait(180);settle();}
      if(name==="repeated-width"){
        for(const w of [761,760,761,759,800,720]){await wait(52);setWidth(w);}
      }
      result=await evaluated;
      audit=await js("probe.audit()");
      if(result.error)throw Error(result.error);
      await wait(35);
      assert.equal(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),"false");
      assert.equal(await js("document.getElementById('page-models').hidden"),false);
      return result.value;
    });
    row.cleanup=audit;
    row.expected=error||"PASS";
    const start=row.trace.findIndex(e=>e.event==="checking");
    const part=row.trace.slice(start);
    const before=part.find(e=>e.event==="before-click");
    const after=part.find(e=>e.event==="after-click");
    const nav=part.find(e=>e.event==="models-click");
    const last=part.at(-1);
    const firstFrames=part.filter(e=>e.event==="animation-frame"&&(!before||e.ms<=before.ms));
    try{
      assert.ok(start>=0&&audit&&Object.values(audit).every(n=>n===0),"pending callbacks at return");
      if(error){
        assert.equal(row.observed,"FAIL");
        assert.ok(row.error.includes(error),row.error);
        assert.equal(row.toggleCount,error==="did not settle"?0:1);
        if(error==="did not settle"){
          const elapsed=part.find(e=>e.event==="settled").ms-part[0].ms;
          assert.ok(elapsed>=990&&elapsed<1250,"unexpected timer delivery "+elapsed);
          if(name==="boundary-761")assert.ok(part.some(e=>e.width===761&&!e.narrow));
        }
        if(name==="close"||name==="glitch"){
          assert.equal(after.expanded,"true");
          assert.ok(part.some(e=>e.event==="injected-close"));
          assert.ok(!nav);
        }
      }else{
        assert.equal(row.observed,"PASS",row.error);
        assert.equal(row.toggleCount,1);
        assert.ok(before.width===target&&before.narrow&&before.expanded==="false");
        assert.ok(after.expanded==="true"&&!after.collapsed);
        assert.ok(nav.expanded==="true"&&nav.ms-after.ms>=34.9&&!nav.models);
        assert.ok(last.models&&last.expanded==="false"&&last.collapsed);
        assert.equal(row.detail.stableFrames,2);
        assert.ok(row.detail.openFrames>=2&&row.detail.openMs>=35);
        assert.ok(row.detail.readyMs<1000);
        assert.ok(firstFrames.length>=2&&firstFrames.slice(-2).every(e=>e.width===target&&e.narrow&&e.collapsed));
        if(name==="delayed-zoom-and-size")assert.ok(row.detail.readyMs>=160);
        if(name==="frame-reset")assert.ok(firstFrames.length>=3&&part.some(e=>e.event==="injected-resize-notification"));
        if(name==="repeated-width")assert.ok([761,760,759,720].every(w=>part.some(e=>e.width===w)));
        if(name==="already-settled"||name==="transition-pending"){
          const change=row.trace.find(e=>e.event==="media-change"&&e.width===720&&e.ms>row.trace.find(t=>t.event==="start").ms);
          assert.ok(change && change.ms<=before.ms);
          assert.equal(change.ms<=part[0].ms,name==="already-settled");
        }
      }
      row.oracle="PASS";
    }catch(e){
      row.oracle="FAIL";
      row.reason=e.message;
      failures.push(name+" "+e.message);
    }
  }
  assert.deepEqual(failures,[]);
};
