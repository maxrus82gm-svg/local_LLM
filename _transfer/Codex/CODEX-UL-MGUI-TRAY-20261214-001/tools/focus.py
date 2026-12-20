import sys,time,json,os
from pathlib import Path
t=Path(__file__).resolve().parents[1]
assert t==Path.cwd().resolve()/'Test/CODEX-UL-MGUI-TRAY-20261214-001'
sys.path.insert(0,str(Path.cwd()/'Manager_Ultra_LLM/Desktop/qa'))
from tray_windows import *
dist=t/sys.argv[1]/'NeuropolisManager-win-x64'
folder=t/sys.argv[2]
folder.mkdir()
os.environ['NEUROPOLIS_DEV_PROFILE']=str(folder)
proc=Launch(dist/'NeuropolisManager.exe',dist)
out={'status':'FAIL','initial_pid':proc.pid,'cycles':[]}
try:
    proc.attach()
    out['start']=proc.check(True)
    time.sleep(.8)
    for i,hold in enumerate([0,.6,.04,.3,0,.7,.12,0]):
        now=time.monotonic()
        states=[]
        row={'delay':hold,'timing':states}
        out['cycles'].append(row)
        def snap(stage):
            fg=user.GetForegroundWindow()
            state=[bool(user.IsWindowVisible(proc.hwnd)),bool(user.IsIconic(proc.hwnd)),fg==proc.hwnd,owner(fg)==proc.pid]
            if not states or states[-1][1:]!=[stage,*state]:
                states.append([round(1000*(time.monotonic()-now)),stage,*state])
        proc.post(proc.hwnd,0x112,0xf020)
        wait(lambda:not user.IsWindowVisible(proc.hwnd),'hide')
        snap('hidden')
        time.sleep(hold)
        snap('restoring')
        proc.notify(0x203)
        end=time.monotonic()+1
        while time.monotonic()<end:
            snap('after')
            time.sleep(.01)
        row['pass']=bool(user.GetForegroundWindow()==proc.hwnd)
        print(i,states,flush=True)
        if not row['pass']:
            proc.repeat(1)
            time.sleep(.25)
            row['activation']=bool(user.GetForegroundWindow()==proc.hwnd)
    if all(r['pass'] for r in out['cycles']):out['status']='PASS'
finally:
    if proc.running():
        proc.menu('quit')
        proc.wait_exit()
    proc.release()
    (folder/'tray-results.json').write_text(json.dumps(out,indent=2),'utf8')
require(out['status']=='PASS','Focus after minimize')
