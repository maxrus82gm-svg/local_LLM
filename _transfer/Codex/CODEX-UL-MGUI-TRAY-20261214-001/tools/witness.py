"""Isolated test copies. Log only method names and counters, never IPC data."""
from entry import safe,t,root,sha
import os,json,shutil,sys,time
sys.path.insert(0,str(root/'Manager_Ultra_LLM/Desktop/qa'))
from tray_windows import Launch,require,user,wait,windows
from capture import capture
source=t/'bin/NeuropolisManager-win-x64'
main=source/'resources/app/main.cjs'
insert=r"""
  const record=event=>require('node:fs').appendFileSync(
    require('node:path').join(process.env.NEUROPOLIS_DEV_PROFILE,'counts.jsonl'),
    JSON.stringify({ms:performance.now(),event})+'\n');
  app.on('browser-window-created',()=>record('window'));
  class Tray extends NativeTray {
    constructor(icon){
      record('tray');
      if(process.env.WITNESS==='failure')throw Error('controlled Tray exception');
      super(icon);
    }
  }
"""
wrap=r"""
    record('worker');
    const original=worker;
    worker={
      command(input){record('command:'+input?.op);return original.command(input);},
      observe(){record('observe');return original.observe();},
      close(){record('close');original.close();}
    };
"""
folder=safe(t/sys.argv[1])
folder.mkdir()
dist=safe(folder/'copy')
shutil.copytree(source,dist)
f=safe(dist/'resources/app/main.cjs')
code=f.read_text('utf8').replace('Menu, Tray, nativeImage } =','Menu, Tray: NativeTray, nativeImage } =')
code=code.replace('  const shell =',insert+'  const shell =').replace('    app.once("before-quit"',wrap+'    app.once("before-quit"')
f.write_bytes(code.encode())
for mode in ['failure','counts']:
    out=folder/mode
    out.mkdir()
    os.environ['NEUROPOLIS_DEV_PROFILE']=str(out)
    os.environ['WITNESS']=mode
    a=Launch(dist/'NeuropolisManager.exe',dist)
    record=dict(status='FAIL',initial_pid=a.pid,mode=mode,modified_copy=sha(f.read_bytes()),original=sha(main.read_bytes()))
    try:
        if mode=='failure':
            def top():
                return next((h for h,cls,title,v in windows(a.pid) if v and title),None)
            hwnd=wait(top,'Visible fallback',35)
            time.sleep(2)
            capture(a,hwnd,out/'fallback.png')
            a.post(hwnd,0x112,0xf020)
            wait(lambda:user.IsIconic(hwnd),'taskbar fallback')
            require(user.IsWindowVisible(hwnd),'lost fallback')
            a.repeat(1)
            wait(lambda:top()==hwnd and user.GetForegroundWindow()==hwnd,'shortcut fallback')
            a.post(hwnd,0x10)
        else:
            a.attach()
            record['start']=a.check(True)
            for i in range(12):
                a.post(a.hwnd,0x10)
                a.check(False)
                if i%2:a.notify(0x203)
                else:a.repeat(1)
                a.check(True)
                time.sleep(.45)
            time.sleep(3)
            a.menu('quit')
        a.wait_exit()
        events=[json.loads(line) for line in (out/'counts.jsonl').read_text('utf8').splitlines()]
        names=[row['event'] for row in events]
        for tag in ['tray','window','worker','command:read','close']:
            require(names.count(tag)==1,tag)
        require(not set(names)-{'window','tray','worker','command:read','observe','close'},'Unrequested command')
        times=[r['ms'] for r in events if r['event']=='observe']
        if mode=='counts':
            require(len(times)>=3 and min(b-a for a,b in zip(times,times[1:]))>=2900,'Wrong observation cadence')
        record.update(status='PASS',events=events)
        print(mode,names)
    finally:
        if a.running() and hasattr(a,'host'):
            a.menu('quit')
            a.wait_exit()
        a.release()
        (out/'results.json').write_text(json.dumps(record,indent=2),'utf8')
