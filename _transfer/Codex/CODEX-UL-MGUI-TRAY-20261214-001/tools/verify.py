"""Read only. From checkout root pass the manifest SHA supplied separately by the author."""
from pathlib import Path, PurePosixPath
import hashlib, json, stat, sys
root=Path.cwd().resolve()
folder=Path(__file__).absolute().parents[1]
def check(ok,label):
    if not ok:raise SystemExit(label)
def sha(b):return hashlib.sha256(b).hexdigest()
def safe(path):
    check(not path.is_symlink() and not getattr(path.lstat(),'st_file_attributes',0)&1024,'linked path')
def read(base,path):
    name=PurePosixPath(path)
    check(bool(path) and name.as_posix()==path and not name.is_absolute() and
          not {'..','.'}.intersection(name.parts) and ':' not in path and '\\' not in path,'bad relative name')
    p=base
    for part in name.parts:
        p=p/part
        safe(p)
    check(p.resolve()==p and p.is_relative_to(base) and p.is_file(),'not a safe file')
    return p.read_bytes()
def members(base):
    for p in base.iterdir():
        safe(p)
        if p.is_dir():yield from members(p)
        else:yield p.relative_to(folder).as_posix()
check(len(sys.argv)==2,'Expected manifest SHA-256 argument')
check(folder==root/'_transfer/Codex/CODEX-UL-MGUI-TRAY-20261214-001','wrong root')
for p in (folder,folder.parent,folder.parent.parent,root):safe(p)
b=read(folder,'manifest.json')
check(sha(b)==sys.argv[1].lower(),'manifest digest mismatch')
m=json.loads(b)
check((m['schema_version'],m['slot'],m['task_id'])==(1,'Codex',folder.name),'identity')
names=[r['path'] for r in m['files']]+['manifest.json']
check(len(names)==len(set(n.casefold() for n in names)) and set(names)==set(members(folder)),'missing/duplicate/extra file')
for row in m['files']:
    data=read(folder,row['path'])
    check(sha(data)==row['sha256'] and len(data)==row['bytes'],row['path'])
print('Packet PASS',len(names),'files',sha(b))
src=read(folder,'source.json')
check(sha(src)==m['source_manifest_sha256'] and sha(read(folder,'application.patch'))==m['tested_diff_sha256'],'source binding')
s=json.loads(src)
normalized=0
for row in s['sources']+s['documents']:
    content=read(root,row['path'])
    if sha(content)!=row['sha256']:
        check(sha(content.replace(b'\r\n',b'\n'))==row['lf_sha256'],'checkout drift: '+row['path'])
        normalized+=1
audit=json.loads(read(folder,'WorkEvidence/audit.json'))
check(s['zip_sha256']==audit['zip_sha256'] and audit['checks']=='PASS','audit')
for k in ('package3','package4','package5'):
    def report(key):return json.loads(read(folder,'WorkEvidence/'+k+'/'+key+'-results.json'))
    for key,rows,ids in [('ui','results','ui_ids'),('package','checks','package_ids')]:
        doc=report(key)
        check(doc['status']=='PASS' and [r['id'] for r in doc[rows]]==audit[ids] and
              all(r['status']=='PASS' for r in doc[rows]),key)
    link=report('tray-lnk')
    check(link['explicit_exit']==0 and len(link['cycles'])==10 and link['cold_burst']['exited']==3,k)
    for row in link['cycles']:
        check(not row['hidden']['visible'] and row['shown']['visible'] and row['shown']['foreground'] and
              all(row['hidden'][n]==row['shown'][n]==link['start'][n] for n in ('hwnd','pid','host','registered')),k)
print('Checkout PASS',len(s['sources'])+len(s['documents']),'files, EOL-only differences:',normalized)
print('PASS 3 package/UI runs, 30 same-window cycles')
