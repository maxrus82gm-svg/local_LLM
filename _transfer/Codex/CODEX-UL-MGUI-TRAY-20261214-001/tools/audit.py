"""Independent local readback for the delivered bytes and the three final full runs."""
from entry import safe,t,sha,root,info,git
import datetime,hashlib,zipfile,json,re,sys
def get(path):return safe(path).read_bytes()
def load(path):return json.loads(get(path).decode('utf-8-sig'))
def digest(path):
    with safe(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def flatten(folder):
    return {f.relative_to(folder).as_posix():digest(f) for f in folder.rglob('*') if f.is_file()}
e=load(t/'entry.json')
assert git('rev-parse','HEAD').decode().strip()==e['refs']['HEAD']
assert info(root/e['excluded']['path'])==e['excluded']
desktop=root/'Manager_Ultra_LLM/Desktop'
frozen=[r['path'] for r in e['sources'] if r['path'].endswith(('qa/runner.cjs','qa/Test-UiResultGate.ps1','desktop_host.py','core-worker.cjs','preload.cjs','Create-DesktopShortcut.ps1','manager-desktop-offline.yml'))]
assert not git('diff','HEAD','--',*frozen)
for before in e['sources']:
    if before['path'] in frozen:assert info(root/before['path'])['sha256']==before['sha256']
build=t/'bin'
dist=build/'NeuropolisManager-win-x64'
archive=dist.with_suffix('.zip')
zip_hash=digest(archive)
assert zip_hash==load(build/'build.json')['zip_sha256']==get(build/(archive.name+'.sha256')).decode().split()[0]
files=flatten(dist)
with zipfile.ZipFile(archive) as z:
    names=[s for s in z.namelist() if not s.endswith('/')]
    assert len(names)==len(set(s.casefold() for s in names))==len(files)==152
    for name,value in files.items():
        assert value==sha(z.read(dist.name+'/'+name)),name
        if name.startswith('resources/app/'):
            assert value==digest(desktop/name.removeprefix('resources/app/')),name
        assert name.split('/')[-1] not in ('qa.cjs','runner.cjs','tray.test.cjs','tray_windows.py')
assert load(dist/'resources/app/package.json')['main']=='main.cjs'
ids=re.findall(r'await check\("(MGUI-[A-Z-]+)"',get(desktop/'qa/runner.cjs').decode())
assert len(ids)==len(set(ids))==10
runner=digest(desktop/'qa/runner.cjs')
checks=['MGUI-'+s for s in 'EXACT-ZIP PE-ARCH PYTHON-PE PYTHON-CORE PACKAGED-EXE SHORTCUT-WINDOWS-POWERSHELL SHORTCUT-NEGATIVE UI-FIXTURE SHORTCUT-INDEPENDENT-READBACK SHORTCUT-LAUNCH TRAY-WINDOW'.split()]
result=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),task=t.name,zip_sha256=zip_hash,bytes=archive.stat().st_size,
    files=files,ui_ids=ids,package_ids=checks,qa_sha256=runner,unchanged=frozen,runs={})
def verify_cycles(doc,manual=False):
    assert doc['status']=='PASS'
    start=doc['start']
    assert start['pid']==doc['initial_pid'] and len(start['registered'])==1
    assert len(doc['cycles'])==10
    for row in doc['cycles']:
        hidden=row['hide' if manual else 'hidden']
        shown=row['shown']
        assert not hidden['visible'] and shown['visible'] and shown['foreground']
        assert shown['maximized']==(not manual)
        assert all(hidden[key]==shown[key]==start[key] for key in ('pid','hwnd','host','registered'))
    burst=doc['new_session' if manual else 'cold_burst']
    assert burst['exited']==len(set(burst['launches']))==3
    assert burst['primary']['pid'] in burst['launches'] and burst['primary']['pid']!=start['pid']
    if not manual:
        assert doc['explicit_exit']==0 and len(doc['negative'])==5
        assert doc['cycles'][1]['TaskbarCreated']=='removed and restored'
    return dict(start=start,cycles=10,burst=burst)
for k in ('package3','package4','package5'):
    folder=t/k
    command=load(t/'logs'/(k+'.json'))
    assert command['exit']==0
    pack=load(folder/'package-results.json')
    ui=load(folder/'ui-results.json')
    assert ui['status']==pack['status']=='PASS'
    assert [r['id'] for r in ui['results']]==ids and [r['id'] for r in pack['checks']]==checks
    assert all(r['status']=='PASS' for r in ui['results']+pack['checks'])
    resize=ui['results'][5]['detail']
    assert len(resize['measurements'])==5 and resize['navigation']['width']==720
    assert len(ui['results'][-1]['detail']['verified'])==6
    assert load(folder/'shortcut-host-results.json')['status']=='PASS'
    assert load(folder/'ui-progress.json')['completed']==ids
    original=folder/'Проверка переноса с пробелами'/dist.name
    assert flatten(original)==files
    fixture=folder/'ui-fixture'
    compared=flatten(fixture)
    assert compared.pop('resources/app/qa.cjs')==runner
    different=[s for s in files if files[s]!=compared[s]]
    assert set(compared)==set(files) and different==['resources/app/package.json']
    meta=load(fixture/'resources/app/package.json')
    assert meta.pop('main')=='qa.cjs' and dict(meta,main='main.cjs')==load(dist/'resources/app/package.json')
    exe=load(folder/'tray-exe-results.json')
    assert exe['status']=='PASS' and exe['explicit_exit']==0 and exe['normal_restore']['foreground']
    row=verify_cycles(load(folder/'tray-lnk-results.json'))
    result['runs'][k]=dict(**row,normal=exe['normal_restore'],seconds=command['duration_s'],resize=resize['navigation'],relocated=152,fixture_matches=151)
    print(k,'exact ZIP and fixture verified, UI 10/10 package 11/11',row['start']['pid'],command['duration_s'],flush=True)
link=load(t/'Tray/link.json')
assert link['sha256'].lower()==digest(t/'Tray/Нейрополис Manager.lnk')
assert link['target']==str(dist/'NeuropolisManager.exe') and link['cwd']==str(dist)
assert link['arguments']=='--user-data-dir="'+str(t/'Tray/profile')+'"'
assert not any((t/'Tray/profile/manager-core-v1'/name).exists() for name in ('manager.json','owner.json'))
result['owner']=verify_cycles(load(t/'Tray/tray-results.json'),True)
focus=[]
for name in ['focus1','focus2','focusFinal']:
    cycles=load(t/name/'tray-results.json')['cycles']
    assert len(cycles)==8
    focus.append(sum(a['pass'] for a in cycles))
assert focus==[0,8,8]
result['focus_correct_out_of_8']=focus
real=load(t/'realFinal/results.json')
assert real['status']=='PASS' and len(real['results'])==20 and all(r['status']=='PASS' for r in real['results'])
steps={i['id']:i for i in real['results']}
core=steps['MGUI-TRAY-CORE']
assert all(core[k]['hwnd']==core['hidden']['hwnd'] for k in ('shown','link'))
assert steps['tray-reconnect']['sameCorePid']==core['corePid'] and steps['graceful-stop-port-released']
st=load(t/'status/results.json')
assert st['status']=='PASS' and st['steps'][-1]['state']=='stopped'
assert len({r['corePid'] for r in st['steps'] if r['state']=='running'})==1
for key in ('failure','counts'):assert load(t/'witness'/key/'results.json')['status']=='PASS'
assert load(t/'watch2.json')['all_observed_exited']
assert load(t/'armQAfinal/package-results.json')['status']=='PASS'
for name,marker in [('nodeFinal','# pass 48'),('gateFinal','UI_RESULT_GATE_PASS=28'),('packagedCoreFinal','Ran 13 tests'),
                     ('legacy','baseline system_alias allowed False expected True'),('current','candidate system_alias allowed True expected True'),
                     ('recoveryFinal','PASS missing profile'),('syntaxFinal','Tampered archive rejected')]:
    assert marker in get(t/'logs'/(name+'.log')).decode()
for item in (t/'logs').glob('*.json'):
    cmd=load(item)
    assert digest(item.with_suffix('.log'))==cmd['sha256']
result['checks']='PASS'
with safe(t/sys.argv[1]).open('x',encoding='utf8') as f:json.dump(result,f,indent=2)
print('Verified',zip_hash,'launcher, normal focus, reconnect and explicit exit')
