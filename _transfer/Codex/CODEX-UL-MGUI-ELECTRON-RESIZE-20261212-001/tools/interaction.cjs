"use strict";
// One phase-aligned stock sequence and one independent Electron pointer route.
module.exports=async({win,runCase,js,click,wait,assert,original})=>{
  const aligned=await runCase("stock-after-frame",async()=>{
    await js(()=>new Promise(resolve=>requestAnimationFrame(()=>{
      probe.stamp("aligned");
      resolve();
    })));
    return original();
  });
  const pointer=await runCase("pointer-on-stable-layout",async()=>{
    await click("#nav-overview");
    win.webContents.setZoomFactor(1);
    win.setContentSize(720,520);
    await wait(250);
    await js(()=>{
      probe.native=[];
      document.addEventListener("click",event=>{
        const target=event.target.closest("button");
        probe.native.push({id:target?.id,ms:performance.now(),trusted:event.isTrusted,detail:event.detail});
      },true);
      probe.stamp("pointer-ready");
    });
    async function press(id){
      const xy=await js("(()=>{const b=document.getElementById("+JSON.stringify(id)+");"+
        "const r=b.getBoundingClientRect();const x=Math.round(r.x+r.width/2),y=Math.round(r.y+r.height/2);"+
        "return {x,y,hit:b.contains(document.elementFromPoint(x,y))};})()");
      assert.ok(xy.hit,"Pointer hit test failed for "+id);
      for(const type of ["mouseMove","mouseDown","mouseUp"]){
        win.webContents.sendInputEvent({type,x:xy.x,y:xy.y,button:"left",clickCount:1});
      }
    }
    assert.equal(await js("innerWidth"),720);
    assert.equal(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),"false");
    assert.equal(await js("document.getElementById('page-models').hidden"),true);
    await press("toggle-nav");
    await wait(250);
    await js("probe.stamp('open-after-hold')");
    assert.equal(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),"true");
    assert.equal(await js("document.querySelector('#nav-models .nav-label').getBoundingClientRect().width>0"),true);
    await press("nav-models");
    await wait(100);
    assert.equal(await js("document.getElementById('toggle-nav').getAttribute('aria-expanded')"),"false");
    assert.equal(await js("document.getElementById('page-models').hidden"),false);
    const events=await js("probe.native");
    assert.deepEqual(events.map(x=>x.id),["toggle-nav","nav-models"]);
    assert.ok(events.every(e=>e.trusted&&e.detail===1));
    return {events,source:"Electron webContents.sendInputEvent",physicalUser:false};
  });
  assert.equal(pointer.observed,"PASS",pointer.error);
  const open=pointer.trace.findIndex(e=>e.event==="after-click");
  const until=pointer.trace.findLastIndex(e=>e.event==="models-click");
  assert.ok(open>0&&until>open&&pointer.toggleCount===1);
  assert.ok(pointer.trace.slice(open,until+1).every(e=>e.width===720&&e.expanded==="true"&&!e.collapsed));
  assert.equal(aligned.toggleCount,1);
  if(aligned.observed==="FAIL"){
    const pressed=aligned.trace.find(e=>e.event==="after-click");
    assert.equal(pressed.expanded,"true");
    assert.ok(aligned.trace.some(e=>e.event==="media-change"&&e.ms>=pressed.ms&&e.expanded==="false"));
    assert.ok(aligned.error.includes("'false' !== 'true'"));
  }
};
