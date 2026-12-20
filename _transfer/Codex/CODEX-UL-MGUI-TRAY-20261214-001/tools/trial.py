from pathlib import Path
import sys,os,time,json
root=Path.cwd()
t=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'Manager_Ultra_LLM/Desktop/qa'))
from tray_windows import *
dist=t/sys.argv[1]/'NeuropolisManager-win-x64'
folder=t/sys.argv[2]
if len(sys.argv)==3:
    folder.mkdir()
    os.environ['NEUROPOLIS_DEV_PROFILE']=str(folder)
    proc=Launch(dist/'NeuropolisManager.exe',dist)
    (folder/'trial.json').write_text(json.dumps({'pid':proc.pid}),'utf8')
    proc.attach()
    time.sleep(1)
else:
    proc=Launch.__new__(Launch)
    proc.pid=json.loads((folder/'trial.json').read_text('utf8'))['pid']
    kernel.OpenProcess.restype=w.HANDLE
    proc.handle=kernel.OpenProcess(0x101000,0,proc.pid)
    name=c.create_unicode_buffer(32768)
    assert kernel.QueryFullProcessImageNameW(proc.handle,0,name,c.byref(w.DWORD(32768))) and Path(name.value)==dist/'NeuropolisManager.exe'
    proc.attach()
print(windows(proc.pid),flush=True)
try:
    if len(sys.argv)==3:
        proc.post(proc.hwnd,0x10)
        time.sleep(.6)
        print('after close',windows(proc.pid))
        proc.notify(0x203)
        time.sleep(.6)
        print('after double-click',windows(proc.pid))
    proc.menu('quit')
    time.sleep(1)
    if proc.running():
        print('after menu',windows(proc.pid),flush=True)
        raise AssertionError('Exit not observed')
    proc.wait_exit()
finally:
    proc.release()
