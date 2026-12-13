"""Independent local readback of fixture content and the unmodified package for each run."""
import datetime, hashlib, json, os, re, stat, subprocess
from pathlib import Path
repo=Path.cwd().resolve()
task=Path(__file__).resolve().parents[1]
assert task==repo/'Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001'
def safe(file):
    assert file.is_relative_to(repo) and file.absolute()==file.resolve()
    for part in (file,*file.parents):
        if part.exists():
            assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return file
def read(file):
    return json.loads(safe(file).read_text('utf-8-sig'))
def digest(file):
    with safe(file).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
entry=read(task/'entry.json')
zip_info=read(task/'package.json')
desktop=repo/'Manager_Ultra_LLM/Desktop'
runner=desktop/'qa/runner.cjs'
base=digest(task/'inputs/runner.cjs')
after=digest(runner)
assert base!=after
ids=entry['ids']
assert ids==re.findall(r'await check\("(MGUI-[A-Z-]+)"', runner.read_text('utf-8'))
assert len(ids)==len(set(ids))==10
assert digest(task/'bin/NeuropolisManager-win-x64.zip')==zip_info['zip_sha256']
expected=zip_info['files']
results={}
for label in ['baseline','green1','green2','green3']:
    directory=task/label
    unpacked=directory/'Проверка переноса с пробелами/NeuropolisManager-win-x64'
    fixture=directory/'ui-fixture'
    original=label=='baseline'
    run=read(task/'logs'/(label+'.json'))
    copied=digest(fixture/'resources/app/qa.cjs')
    assert copied==(base if original else after)
    assert 'qa.cjs'==read(fixture/'resources/app/package.json')['main']
    assert read(unpacked/'resources/app/package.json')['main']=='main.cjs'
    assert all(not (unpacked/name).exists() for name in ('resources/app/runner.cjs','resources/app/qa.cjs'))
    actual={p.relative_to(unpacked).as_posix() for p in unpacked.rglob('*') if p.is_file()}
    assert actual==set(expected)
    # Test-Desktop already checked every byte. Recheck the extraction here and
    # compare the fixture to it. Only the entry in package.json and qa.cjs vary.
    assert {p.relative_to(fixture).as_posix() for p in fixture.rglob('*') if p.is_file()}==actual|{'resources/app/qa.cjs'}
    for rel,h in expected.items():
        assert digest(unpacked/rel)==h,rel
        if rel!='resources/app/package.json':
            assert digest(fixture/rel)==h,rel
    meta=read(fixture/'resources/app/package.json')
    meta['main']='main.cjs'
    assert meta==read(unpacked/'resources/app/package.json')
    ui=read(directory/'ui-results.json')
    pack=read(directory/'package-results.json')
    elapsed=read(directory/'ui-timing.json')
    rows=ui['results']
    resize=rows[5]
    assert [r['id'] for r in rows]==ids[:len(rows)]
    assert elapsed['exit']==run['exit']
    if original:
        assert len(rows)==6 and resize['status']=='FAIL' and "'false' !== 'true'" in resize['error']
        assert all(r['status']=='PASS' for r in rows[:5]) and run['exit']==1
        assert [x['id'] for x in pack['checks'] if x['status']=='FAIL']==['MGUI-SHORTCUT-WINDOWS-POWERSHELL']
    else:
        assert len(rows)==len(pack['checks'])==10
        assert ui['status']==pack['status']=='PASS' and run['exit']==0
        assert all(x['status']=='PASS' for x in rows+pack['checks'])
        assert read(directory/'shortcut-host-results.json')['exit_code']==0
        measures=resize['detail']['measurements']
        assert [m['requested']+[m['zoom']] for m in measures]==[[1120,700,1],[840,580,1],[720,480,1],[840,580,1.5],[800,540,2]]
        for m in measures:
            assert not m['over']
            for key in ('workspace','content'):
                assert m[key][1]<=m[key][0]+2
        nav=resize['detail']['navigation']
        assert nav['width']==720 and nav['stableFrames']==2 and 0<=nav['readyMs']<1000
        assert nav['openFrames']>=2 and nav['openMs']>=35
    results[label]=dict(package_status=pack['status'],ui_status=ui['status'],ui_count=len(rows),
        package_count=len(pack['checks']),ui_fixture_sha256=copied,zip_sha256=zip_info['zip_sha256'],
        rechecked_distribution_files=len(expected),rechecked_matching_fixture_files=len(expected)-1,
        only_fixture_exceptions=['resources/app/qa.cjs','resources/app/package.json:main'],
        seconds=run['duration_s'],elapsed=elapsed,resize_ms=resize['ms'],
        navigation=resize.get('detail',{}).get('navigation'),screens={s.name:digest(s) for s in directory.glob('*.png')})
    print(label,ui['status'],len(rows),'UI,',len(pack['checks']),'package;',copied,'fixture byte check PASS')
runs=sorted((read(p) for p in (task/'logs').glob('*.json')),key=lambda x:x['utc'])
names=[r['name'] for r in runs]
pos=names.index('green1')
assert names[pos:pos+3]==['green1','green2','green3']
assert [r['name'] for r in runs if r['exit']] == ['baseline','candidateTrace','nodeDesktop']
for run in runs:
    assert run['sha256']==digest(task/'logs'/(run['name']+'.log'))
assert 'UI_RESULT_GATE_PASS=28' in (task/'logs/resultGate.log').read_text()
assert '# pass 38' in (task/'logs/nodeDesktopNative.log').read_text()
assert 'Ran 13 tests' in (task/'logs/packagedCore.log').read_text()
assert 'candidate system_alias allowed True expected True' in (task/'logs/profileCurrent.log').read_text()
assert 'baseline system_alias allowed False expected True' in (task/'logs/profile212.log').read_text()
for name in ('alignedCandidate','candidateMatrix','candidateTrace'):
    assert read(task/name/'trace.json')['sha256']==after
for name in ('stockTrace','inputTrace'):
    assert read(task/name/'trace.json')['sha256']==base
matrix=read(task/'candidateMatrix/trace.json')['cases']
assert len(matrix)==13 and all(c['oracle']=='PASS' and not any(c['cleanup'].values()) for c in matrix)
assert sum(c['observed']=='FAIL' for c in matrix)==6
assert [c['name'] for c in read(task/'candidateTrace/trace.json')['cases'] if c['oracle']=='FAIL']==['frame-reset']
old,real=read(task/'inputTrace/trace.json')['cases']
assert old['observed']=='FAIL' and real['observed']=='PASS'
def difference(row,end,start):
    events=row['trace']
    def last(key):
        return next(e['ms'] for e in reversed(events) if e['event']==key)
    return round(last(end)-last(start),3)
late=difference(old,'media-change','after-click')
early=difference(read(task/'stockTrace/trace.json')['cases'][0],'media-change','before-click')
held=difference(real,'models-click','after-click')
assert late>0>early and held>35
assert all(e['trusted'] for e in real['detail']['events'])
traces=dict(late_after_click_ms=late,early_before_click_ms=early,pointer_open_to_navigation_ms=held,controls=len(matrix),
            verified_positives=7,verified_negatives=6)
print('Trace proof',traces)
audit=dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),task=task.name,
           results=results,trace_proof=traces,base_runner=base,tested_runner=after,ids=ids,checks='PASS')
safe(task/'audit.json').write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
