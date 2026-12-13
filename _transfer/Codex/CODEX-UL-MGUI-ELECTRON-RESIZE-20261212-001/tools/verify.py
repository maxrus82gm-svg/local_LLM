"""Read-only packet and tested checkout verification. Supply the owner's manifest SHA-256."""
import hashlib, json, stat, sys
from pathlib import Path, PurePosixPath
repo=Path.cwd().resolve()
folder=Path(__file__).resolve().parents[1]
def check(ok,reason):
    if not ok:raise SystemExit(reason)
def sha(b):
    return hashlib.sha256(b).hexdigest()
def safe(path):
    check(not path.is_symlink() and not getattr(path.lstat(),"st_file_attributes",0)&getattr(stat,'FILE_ATTRIBUTE_REPARSE_POINT',1024),'unsafe file type')
def get(root,name):
    rel=PurePosixPath(name)
    check(bool(name) and not rel.is_absolute() and rel.as_posix()==name and not {'..','.'}.intersection(rel.parts) and ':' not in name and '\\' not in name,'unsafe name')
    p=root/name
    check(p.resolve()==p and p.is_relative_to(root),'path mismatch '+name)
    safe(p)
    return p.read_bytes()
def listing(p):
    for f in p.iterdir():
        safe(f)
        if f.is_dir():yield from listing(f)
        else:
            check(f.is_file(),'unsupported file')
            yield f.relative_to(folder).as_posix()
check(len(sys.argv)==2,'Run from the repository root with the expected manifest SHA-256')
m=get(folder,'manifest.json')
check(sha(m)==sys.argv[1].lower(),'manifest digest mismatch')
data=json.loads(m)
check(data['schema_version']==1 and data['slot']=='Codex' and data['task_id']==folder.name,'wrong identity')
files=data['files']
names=[x['path'] for x in files]+['manifest.json']
check(len(names)==len(set(n.casefold() for n in names)),'duplicate member')
check(set(names)==set(listing(folder)),'missing or extra file')
for row in files:
    b=get(folder,row['path'])
    check(sha(b)==row['sha256'] and len(b)==row['bytes'],'member mismatch '+row['path'])
source=get(folder,'source.json')
check(sha(source)==data['source_manifest_sha256'] and sha(get(folder,'application.patch'))==data['tested_diff_sha256'],'provenance mismatch')
print('Packet PASS',len(files),'members plus manifest',sha(m))
sources=json.loads(source)
count=0
normalized=0
for group in ('tested_sources','documents'):
    for row in sources[group]:
        b=get(repo,row['path'])
        if sha(b)!=row['sha256']:
            check(sha(b.replace(b'\r\n',b'\n'))==row['lf_sha256'],'checkout mismatch '+row['path'])
            normalized+=1
        count+=1
audit=json.loads(get(folder,'WorkEvidence/audit.json'))
check(sha(get(folder,'tests/runner.cjs'))==audit['tested_runner'],'test copy mismatch')
for label in ['green1','green2','green3']:
    details=audit['results'][label]
    check(details['ui_fixture_sha256']==audit['tested_runner'] and details['zip_sha256']==sources['zip_sha256'],'wrong executable or runner')
    ui=json.loads(get(folder,'WorkEvidence/'+label+'/ui-results.json'))
    pack=json.loads(get(folder,'WorkEvidence/'+label+'/package-results.json'))
    check(ui['status']==pack['status']=='PASS' and [r['id'] for r in ui['results']]==audit['ids'],'bad UI status or inventory')
    check(len(ui['results'])==len(pack['checks'])==10 and all(x['status']=='PASS' for x in ui['results']+pack['checks']),'gate failed')
print('Checkout PASS',count,'entries,',normalized,'EOL-only differences. Electron and package receipts verified for 3 runs.')
