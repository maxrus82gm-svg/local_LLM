from pathlib import Path
import hashlib,stat,subprocess,sys,datetime,json,platform,re
root=Path.cwd().resolve()
t=Path(__file__).resolve().parents[1]
assert root==Path(r'M:\GitHub\local_LLM') and t==root/'Test/CODEX-UL-MGUI-TRAY-20261214-001'
def safe(p):
    assert p.resolve()==p and p.is_relative_to(root)
    for part in (p,*p.parents):
        if part.exists():assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return p
def git(*a):return subprocess.check_output(['git','--no-optional-locks','-c','core.quotepath=false',*a])
def sha(b):return hashlib.sha256(b).hexdigest()
def info(p):
    b=safe(p).read_bytes()
    rel=p.relative_to(root).as_posix()
    return dict(path=rel,bytes=len(b),sha256=sha(b),lf_sha256=sha(b.replace(b'\r\n',b'\n')))
if __name__=='__main__':
    head='8a05f1ae67f6fc28ea73795100bbd324830a1695'
    h219='07adcfc32d74356d3cbf497228b8a3934923bf32'
    refs={k:git('rev-parse',k).decode().strip() for k in ('HEAD','main','GPT_2_local','origin/main','origin/GPT_2_local')}
    assert set(refs.values())=={head}
    commits=git('log','-5','--format=%H').decode().splitlines()
    assert commits==[head,'444438fd0f541bae606f7d18ad3ec943c20f05eb','45208793e0dcc5859f85da2f76b2e2c40b2a592e','51d02beea2822bbf80bc8770e30c42869421fca7',h219]
    for h in commits[1:]:git('merge-base','--is-ancestor',h,head)
    changed=git('diff','--name-only',commits[2],head).decode().splitlines()
    assert all(x.startswith('Documents/') for x in changed)
    dirty=git('status','--porcelain=v1').decode().splitlines()
    assert dirty==[' M Documents/.obsidian/graph.json']
    graph=info(root/'Documents/.obsidian/graph.json')
    assert graph['sha256']=='6754db7163e49a56124d46b353a5cb87fc1719b8fae93c56fb31d89f12b18470'
    docs={i:info(next((root/'Documents').glob(i+'_*md'))) for i in ('00','000','03','05','07','09','13','18','24','25','26','26.1','27')}
    for k,v in docs.items():
        v['blob']=git('rev-parse','HEAD:'+v['path']).decode().strip()
        assert sha(git('show','HEAD:'+v['path']))==v['lf_sha256']
        if k in ('00','000','07','18','25'):assert b'TEST-EVIDENCE-EXCHANGE-01' in (root/v['path']).read_bytes()
    assert docs['27']['blob']=='4c0524ef78029ac439837665d91bc3fe6aca3b2c'
    assert docs['25']['blob']=='1f8ab02bf90c7825e0409f81b05cb178f657093b'
    card=(root/docs['07']['path']).read_text('utf8')
    archived='\n'.join(git('show',h219+':'+docs['07']['path']).decode().splitlines()[70:97])
    assert sha(archived.encode())=='340a53aa09d02e44b9a21e0413974efc01c59f90ac690ace47d43e4129536340'
    assert '# '+t.name+'\n' in card.split('### БЛОК 1.1')[0] and archived in card.split('### БЛОК 1.1')[1]
    for k in ('05','09'):
        assert any('CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001' in s and h219+'/Documents/07_' in s and '#L71-L97' in s for s in (root/docs[k]['path']).read_text('utf8').splitlines())
    data=[]
    for rel in git('ls-files','-z','--','Manager_Ultra_LLM','.github/workflows/manager-desktop-offline.yml','Dev_Test_manager_client/README.md').decode().rstrip('\0').split('\0'):
        row=info(root/rel)
        row['blob']=git('rev-parse','HEAD:'+rel).decode().strip()
        data.append(row)
    desk=root/'Manager_Ultra_LLM/Desktop'
    for name in ('main.cjs','window.cjs','Build-Desktop.ps1','Test-Desktop.ps1','ui/manager.js','ui/index.html','qa/runner.cjs'):
        safe(t/'inputs'/Path(name).name).write_bytes((desk/name).read_bytes())
    for k in ('07','25'):
        f=root/docs[k]['path']
        safe(t/'inputs'/f.name).write_bytes(f.read_bytes())
    archives=[info(root/'Test/CODEX-UL-MGUI-03B2-03C-20261210-001/assets'/n) for n in ('electron.zip','python-amd64.zip','arm.zip','python-arm64.zip')]
    for row in archives:assert row['sha256'] in (desk/'Build-Desktop.ps1').read_text('utf8')
    result=dict(task_id=t.name,utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),refs=refs,branch=git('branch','--show-current').decode().strip(),history=commits,doc_changes_from_221=changed,dirty=dirty,excluded=graph,docs=docs,archived_219=sha(archived.encode()),sources=data,archives=archives,windows=platform.version(),architecture=platform.machine(),python=sys.version,versions={k:subprocess.check_output([k,'--version']).decode().strip() for k in ['git','node','pwsh']},block_read='000 5.1.4 and 27, LEGACY-LIVE-01 / LEGACY-CAPACITY-01 REMOVE PENDING')
    with safe(t/'entry.json').open('x',encoding='utf-8') as f:json.dump(result,f,ensure_ascii=False,indent=2)
    print(head,len(data),'source files, four pinned archives, prior card and scope PASS')
