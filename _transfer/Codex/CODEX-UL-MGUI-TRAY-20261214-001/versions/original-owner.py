from pathlib import Path
import sys,time,os,json
t=Path(__file__).resolve().parents[1]
assert t==Path.cwd().resolve()/'Test/CODEX-UL-MGUI-TRAY-20261214-001'
sys.path.insert(0,str(Path.cwd()/'Manager_Ultra_LLM/Desktop/qa'))
from tray_windows import Launch,require,wait,windows,icon_ids,cold_burst
from capture import capture,capture_menu
dist=t/sys.argv[1]/'NeuropolisManager-win-x64'
folder=t/sys.argv[2]
profile=folder/'profile'
link=folder/'Нейрополис Manager.lnk'
assert not os.environ.get('NEUROPOLIS_DEV_PROFILE')
assert folder.resolve().parent==t and link.resolve()==link
assert json.loads((folder/'link.json').read_text('utf-8-sig'))['arguments']=='--user-data-dir="'+str(profile)+'"'
state=profile/'manager-core-v1'
assert not state.exists()
proc=Launch(link,dist)
result={'status':'FAIL','initial_pid':proc.pid,'physical_mouse':'NOT RUN','cycles':[]}
try:
    proc.attach()
    result['start']=proc.check(True)
    assert len(proc.icons)==1
    wait(lambda:(state/'lifetime.lock').is_file(),'explicit profile path',12)
    time.sleep(.6)
    result['profile_confirmed']=True
    assert not (state/'manager.json').exists() and not (state/'owner.json').exists()
    capture(proc,proc.hwnd,folder/'overview.png')
    capture_menu(proc,folder/'menu.png')
    for index in range(10):
        row={}
        if index%3==0:proc.post(proc.hwnd,0x10)
        elif index%3==1:proc.post(proc.hwnd,0x112,0xf020)
        else:proc.menu('hide')
        row['hide']=proc.check(False)
        if index%3==0:row['secondary_exit_zero']=proc.repeat(2 if not index else 1)
        elif index%3==1:proc.notify(0x203)
        else:proc.menu('open')
        row['shown']=proc.check(True)
        result['cycles'].append(row)
    proc.menu('quit')
    proc.wait_exit()
    assert not windows(proc.pid) and not icon_ids(proc.host)
    result['new_session']=cold_burst(link,dist)
    assert not (state/'manager.json').exists() and not (state/'owner.json').exists()
    result.update(exit=0,auto_started_core=False,status='PASS')
finally:
    if proc.running() and hasattr(proc,'host'):
        proc.menu('quit')
        proc.wait_exit()
    proc.release()
    (folder/'tray-results.json').write_text(json.dumps(result,indent=2),'utf8')
