"""Pin the #219 checkout, the retained #218 card, and the historical failures."""
import datetime, hashlib, json, os, platform, re, stat, subprocess, sys
from pathlib import Path
root = Path.cwd().resolve()
task = Path(__file__).resolve().parents[1]
head = '07adcfc32d74356d3cbf497228b8a3934923bf32'
parent = '651a809e75e41bea10670e12f309e4ad623c4b43'
prior = root / '_transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001'
desktop = root / 'Manager_Ultra_LLM/Desktop'
def safe(p):
    p = p.absolute()
    assert p.resolve() == p and p.is_relative_to(root), p
    for part in [p, *p.parents]:
        if part.exists():
            assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT, part
    return p
def sha(data):
    return hashlib.sha256(data).hexdigest()
def info(p):
    b = safe(p).read_bytes()
    return dict(path=p.relative_to(root).as_posix(), bytes=len(b), sha256=sha(b), lf_sha256=sha(b.replace(b'\r\n', b'\n')))
def git(*args):
    return subprocess.check_output(['git', '--no-optional-locks','-c','core.quotepath=false',*args])
def load(p):
    return json.loads(safe(p).read_text('utf-8-sig'))
def save(p, data):
    with safe(p).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(data,f,ensure_ascii=False,indent=2)
        f.write('\n')
assert root==Path(r'M:\GitHub\local_LLM') and task==root/'Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001'
safe(task)
assert git('rev-parse','HEAD','HEAD^').decode().splitlines()==[head,parent]
changed=git('diff','--name-only',parent,head).decode().splitlines()
assert changed and all(name.startswith('Documents/') for name in changed)
dirty=git('status','--porcelain=v1').decode().splitlines()
assert not set(dirty)-{' M Documents/.obsidian/workspace.json'}
doc_names=['00','000','05','07','09','13','18','24','25','26','26.1','27']
docs={i:next((root/'Documents').glob(i+'_*md')) for i in doc_names}
doc_info={i:info(doc) for i,doc in docs.items()}
card=docs['07'].read_text('utf-8-sig')
assert card.count('# '+task.name+'\n')==1
old_text='\n'.join(git('show',parent+':'+doc_info['07']['path']).decode().splitlines()[70:237])
old_hash=sha(old_text.encode())
assert old_hash=='98b8f85a46d855835fa6b0e184e3718644888fbe72b28a1959122b142ac334c6'
assert old_text in card.split('### БЛОК 1.1 —')[1].split('### БЛОК 2 —')[0]
for k in ('05','09'):
    a=docs[k].read_text('utf-8-sig')
    assert parent+'/Documents/07_' in a and '#L71-L237' in a and prior.name in a
assert old_hash in docs['09'].read_text('utf-8-sig')
block=git('rev-parse','HEAD:'+doc_info['27']['path']).decode().strip()
assert block=='4c0524ef78029ac439837665d91bc3fe6aca3b2c'
for i in ('00','000','07','18','25'):
    assert 'TEST-EVIDENCE-EXCHANGE-01' in docs[i].read_text('utf-8-sig')
assert 'TEST-REGISTRY-01' in docs['000'].read_text('utf-8-sig')
for doc in ('07','25'):
    safe(task/'inputs'/docs[doc].name).write_bytes(docs[doc].read_bytes())
prior_manifest=load(prior/'manifest.json')
assert sha((prior/'manifest.json').read_bytes())=='c17ef2b5a4051fb19837c70f5b35562c3367df012e71008a72d7f3e4fe08dcf6'
assert set(r['path'] for r in prior_manifest['files'])|{'manifest.json'}=={p.relative_to(prior).as_posix() for p in prior.rglob('*') if p.is_file()}
for row in prior_manifest['files']:
    data=safe(prior/row['path']).read_bytes()
    assert len(data)==row['bytes'] and sha(data)==row['sha256']
cmds=load(prior/'commands.json')['commands']
for command in cmds:
    assert command['cmd'] and type(command['exit'])==int
history={}
for tag in ('uiFinal','ui2','ui3','ui4','proposed1','proposed2','proposed3'):
    data=load(prior/'WorkEvidence'/(tag+'-ui.json'))
    history[tag]=dict(status=data['status'],count=len(data['results']),resize=data['results'][5])
assert [h['status'] for h in history.values()]==['FAIL','FAIL','PASS','FAIL','PASS','PASS','PASS']
for tag in ('base','candidate'):
    data=load(prior/'WorkEvidence'/('resize-'+tag+'.json'))
    tail={x['event']:x for x in data['trace']}
    history[tag]=dict(observed=data['observedExpanded'],change_minus_click_ms=round(tail['media-change']['ms']-tail['before-click']['ms'],3))
sources=[]
for s in git('ls-files','-z','--','Manager_Ultra_LLM','.github/workflows/manager-desktop-offline.yml').split(b'\0'):
    if not s:continue
    path=s.decode()
    row=info(root/path)
    row['blob']=git('rev-parse','HEAD:'+path).decode().strip()
    sources.append(row)
assets=root/'Test/CODEX-UL-MGUI-03B2-03C-20261210-001/assets'
archives=[info(assets/x) for x in ('electron.zip','python-amd64.zip')]
for x in archives:
    assert x['sha256'] in (desktop/'Build-Desktop.ps1').read_text('utf-8-sig')
runner=desktop/'qa/runner.cjs'
safe(task/'inputs/runner.cjs').write_bytes(runner.read_bytes())
gates=(desktop/'qa/Test-UiResultGate.ps1').read_text('utf-8-sig')
ids=re.findall(r"^    '(MGUI-[A-Z-]+)'$",gates,re.M)
assert len(ids)==10 and ids==re.findall(r'await check\("(MGUI-[A-Z-]+)"', runner.read_text('utf-8-sig'))
save(task/'entry.json',dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),task=task.name,head=head,parent=parent,
    branch=git('branch','--show-current').decode().strip(),local_refs={k:git('rev-parse',k).decode().strip() for k in ('main','GPT_2_local','origin/main','origin/GPT_2_local')},
    dirty=dirty,documentation_only=changed,docs=doc_info,previous_task_original_sha256=old_hash,block=block,ids=ids,history=history,
    history_manifest=info(prior/'manifest.json'),verified_previous_members=len(prior_manifest['files']),previous_command_count=len(cmds),
    sources=sources,archives=archives,windows=platform.version(),architecture=platform.machine(),python=sys.version,versions={name:subprocess.check_output([name,'--version']).decode().strip() for name in ['git','node','pwsh']}))
print('PASS preflight: original and archived tasks,',len(sources),'sources,',len(prior_manifest['files']),'previous packet members,',len(cmds),'historical commands;',history['base'],history['candidate'])
