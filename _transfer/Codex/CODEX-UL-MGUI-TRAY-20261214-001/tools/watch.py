"""Observe only the QA shortcut's own Windows process tree."""
from entry import safe,t,root,sha
import os,json,sys,time
sys.path.insert(0,str(root/'Manager_Ultra_LLM/Desktop/qa'))
from tray_windows import Launch,require,user,kernel,windows,wait,icon_ids,c,w
class Entry(c.Structure):
    _fields_=[('size',w.DWORD),('usage',w.DWORD),('pid',w.DWORD),('heap',c.c_size_t),
              ('module',w.DWORD),('threadCount',w.DWORD),('parent',w.DWORD),
              ('priority',w.LONG),('flags',w.DWORD),('name',w.WCHAR*260)]
kernel.CreateToolhelp32Snapshot.restype=w.HANDLE
kernel.Process32FirstW.argtypes=kernel.Process32NextW.argtypes=[w.HANDLE,c.POINTER(Entry)]
def children(pid):
    h=kernel.CreateToolhelp32Snapshot(2,0)
    try:
        row=Entry(c.sizeof(Entry))
        assert kernel.Process32FirstW(h,c.byref(row))
        rows={}
        while True:
            rows[row.pid]=(row.parent,row.name)
            if not kernel.Process32NextW(h,c.byref(row)):break
        tree={pid}
        while True:
            add={p for p,(parent,name) in rows.items() if parent in tree and p not in tree}
            if not add:break
            tree.update(add)
        return {p:rows[p][1] for p in tree if p!=pid},{p:rows[p][0] for p in tree if p!=pid}
    finally:kernel.CloseHandle(h)
dist=t/'bin/NeuropolisManager-win-x64'
folder=t/'Tray'
link=safe(folder/'Нейрополис Manager.lnk')
require(sha(link.read_bytes())==json.loads((folder/'link.json').read_text('utf-8-sig'))['sha256'].lower(),'Link changed')
assert not os.environ.get('NEUROPOLIS_DEV_PROFILE')
a=Launch(link,dist)
rows=[]
workers=set()
consoles=set()
observed=set()
data=dict(status='FAIL',initial_pid=a.pid,scope='sampled process tree; no OS hooks',samples=rows)
try:
    a.attach()
    data['start']=a.check(True)
    time.sleep(1.2)
    for visibility in [True,False,True]:
        if not visibility:a.post(a.hwnd,0x10)
        elif rows:a.notify(0x203)
        a.check(visibility)
        start=time.monotonic()
        while time.monotonic()-start<4.2:
            child,parents=children(a.pid)
            observed.update(child)
            consoles.update(p for p,n in child.items() if n.lower()=='conhost.exe')
            worker=[p for p,n in child.items() if n.lower()=='python.exe']
            workers.update(worker)
            row=dict(visible=visibility,at_ms=round((time.monotonic()-start)*1000),children=child,parents=parents,
                     visible_child_count=sum(r[3] for p in child for r in windows(p)),
                     other_visible_main=sum(r[3] for r in windows(a.pid) if r[0]!=a.hwnd))
            rows.append(row)
            require(len(worker)==1 and len(workers)==1,'Worker duplicated or replaced')
            require(not row['visible_child_count'] and not row['other_visible_main'],'Unexpected window')
            require(len(consoles)<=1 and all(parents[p]==worker[0] for p in consoles if p in parents),'Console host not tied to sole worker')
            require(all(n.lower() in ('neuropolismanager.exe','python.exe','conhost.exe') for n in child.values()),'Unexpected child')
            require(bool(user.IsWindowVisible(a.hwnd))==visibility,'Visibility changed')
            time.sleep(.17)
    a.menu('quit')
    a.wait_exit()
    require(not windows(a.pid) and not icon_ids(a.host),'Native UI remained')
    kernel.OpenProcess.restype=w.HANDLE
    def ended(pid):
        h=kernel.OpenProcess(0x100000,False,pid)
        if not h:return c.get_last_error()==87
        try:return kernel.WaitForSingleObject(h,0)==0
        finally:kernel.CloseHandle(h)
    wait(lambda:all(ended(pid) for pid in observed),'all children exited',15)
    data.update(status='PASS',worker=list(workers)[0],explicit_exit=0,all_observed_exited=True)
finally:
    if a.running() and hasattr(a,'host'):
        a.menu('quit')
        a.wait_exit()
    a.release()
    with safe(t/(sys.argv[1]+'.json')).open('x') as f:json.dump(data,f,indent=2)
print('PASS',len(rows),'samples, one worker, no unexpected visible Windows or child processes')
