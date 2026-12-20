"""Isolated Windows tray readback using the packaged-core test fixture and stock shell."""
import json,sys,os,time,secrets
from pathlib import Path
from entry import safe,t,root
qa=root/'Manager_Ultra_LLM/Desktop/qa'
sys.path.insert(0,str(qa))
from tray_windows import Launch,require,wait,windows,icon_ids
from capture import capture_menu
dist=safe(t/'bin/NeuropolisManager-win-x64')
out=safe(t/sys.argv[1])
assert out.parent==t and not out.exists()
sys.argv[1:]=[str(dist),str(out)]
import test_packaged_core as suite
case=suite.Package('test_strict_input_no_write')
case.setUp()
os.environ['NEUROPOLIS_DEV_PROFILE']=str(case.home)
evidence=dict(status='FAIL',fixture='test_packaged_core synthetic CLI and empty catalog; real core and UI',steps=[])
proc=None
def check(stage,state):
    result=case.state()
    require(result['state']==state,stage)
    evidence['steps'].append(dict(stage=stage,corePid=result['pid'],state=state,shellPid=proc.pid))
    return result
def open_shell():
    app=Launch(dist/'NeuropolisManager.exe',dist)
    app.attach()
    app.check(True)
    return app
def quit_shell(proc):
    proc.menu('quit')
    proc.wait_exit()
    require(not windows(proc.pid) and not icon_ids(proc.host),'Tray leaked')
    proc.release()
try:
    case.save()
    proc=open_shell()
    time.sleep(2)
    s=check('open','stopped')
    capture_menu(proc,out/'stopped.png')
    started=case.act('start',s)
    require(started.get('state')=='running','Start failed')
    time.sleep(5)
    capture_menu(proc,out/'running.png')
    check('before hiding','running')
    key=safe(case.root/'viewer.key')
    original=key.read_bytes()
    try:
        key.write_bytes(secrets.token_hex(40).encode('ascii'))
        time.sleep(5)
        capture_menu(proc,out/'unreachable.png')
    finally:
        key.write_bytes(original)
    time.sleep(5)
    proc.menu('hide')
    proc.check(False)
    hidden=check('hidden','running')
    require(hidden['instance']==started['instance'],'Instance changed')
    capture_menu(proc,out/'hidden.png')
    quit_shell(proc)
    after=check('shell exited','running')
    require(after['pid']==hidden['pid'] and after['instance']==started['instance'],'Core terminated with shell')
    proc=None
    proc=open_shell()
    time.sleep(2)
    same=check('new shell','running')
    require(same['pid']==after['pid'] and same['instance']==after['instance'],'Core replaced')
    capture_menu(proc,out/'reconnected.png')
    quit_shell(proc)
    proc=None
    require(case.act('stop',same).get('state')=='stopped','Normal stop')
    evidence['steps'].append(dict(stage='explicit core stop',state=case.state()['state']))
    evidence['status']='PASS'
finally:
    try:
        if proc and proc.running():quit_shell(proc)
    finally:
        case.cleanup_core()
        (out/'results.json').write_text(json.dumps(evidence,indent=2),'utf8')
print(json.dumps(evidence))
