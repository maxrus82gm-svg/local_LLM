"""Independent DOM readback using exclusively the current task's stopped HOME fixture."""
from pathlib import Path
import json, os, socket, subprocess, sys, time, urllib.request
from desktop_host import dispatch
from private_profile import Profile
from windows_process import NativeWindows
task=Path(__file__).resolve().parent
assert task==Path.cwd().resolve()/'Test'/'CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001'
data,output,executable=map(lambda x:Path(x).resolve(),sys.argv[1:4])
assert all(p.is_relative_to(task) for p in (data,output,executable))
output.mkdir()
profiles=[Profile(data/str(i)) for i in range(2)]
sys.path.insert(0,str(Path.cwd()/'Client_Ultra_LLM'))
from web_client import ensure_private_dir
local=ensure_private_dir(output/'client-private')
(local/'managers.json').write_bytes((data/'client-private'/'managers.json').read_bytes())
portfile=local/'.web-client.port'
assert not portfile.exists()
def state(p): return dispatch(p,{'v':1,'op':'read'})
def action(p,op):
    current=state(p)
    return dispatch(p,dict(v=1,op=op,revision=current['revision'],instance=current['instance']))
open_ports={r['port'] for r in NativeWindows().listeners()}
for i,p in enumerate(profiles):
    cfg=p.json('manager.json')
    assert cfg['manager_id']==f'instrument-{i}' and cfg['bind_host']=='127.0.0.1'
    assert all(Path(cfg[k]).resolve().is_relative_to(task) for k in ('cert_file','key_file','colibri_root','models_root'))
    assert state(p)['state']=='stopped'
    assert not open_ports.intersection([cfg['listen_port'],*[s['api_port'] for s in cfg['slots']]])
started=[]
client=None
url=None
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
def fetch(route):
    with opener.open(url+route,timeout=12) as res:return json.load(res)
try:
    for p in profiles:
        started.append(p)
        assert action(p,'start')['state']=='running'
    client=subprocess.Popen([str(executable),'--config-dir',str(local),'--no-browser'],cwd=output)
    until=time.monotonic()+35
    while time.monotonic()<until:
        if client.poll() is not None:raise RuntimeError('Client exited during startup')
        port=portfile.read_text(encoding='ascii').strip() if portfile.is_file() else ''
        if port.isdecimal() and any(r['port']==int(port) and r['pid']==client.pid for r in NativeWindows().listeners()):
            url='http://127.0.0.1:'+port
            break
        time.sleep(.1)
    if not url:raise RuntimeError('owned Client did not publish a listening port')
    until=time.monotonic()+20
    while True:
        rows=fetch('/api/status')['managers']
        if len(rows)==2 and all(r['data'] and r['data']['telemetry']['gpu']['state']=='live' and
                r['data']['telemetry']['cpu']['state']=='live' for r in rows):break
        if time.monotonic()>until:raise RuntimeError('sources remained unavailable')
        time.sleep(.3)
    subprocess.run(['node',str(task/'home-dom.mjs'),url,str(output)],check=True,timeout=75)
finally:
    try:
        if client and client.poll() is None and url:
            csrf=fetch('/api/session')['csrf']
            req=urllib.request.Request(url+'/api/shutdown',data=b'{}',headers={'Content-Type':'application/json','Origin':url,'X-Ultra-CSRF':csrf})
            with opener.open(req,timeout=6) as res:assert res.status==200
            assert client.wait(15)==0
    finally:
        if client and client.poll() is None:
            client.terminate();client.wait(8)
        for p in reversed(started):
            if state(p)['state']=='running':assert action(p,'stop')['state']=='stopped'
