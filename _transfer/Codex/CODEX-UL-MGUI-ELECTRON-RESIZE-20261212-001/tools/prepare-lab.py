"""Make a separate Electron test entry. Verify all shipped bytes before copying."""
import hashlib, json, shutil, stat, subprocess, zipfile
from pathlib import Path
repo=Path.cwd().resolve()
task=Path(__file__).resolve().parents[1]
assert task==repo/'Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001'
build=task/'bin'
dist=build/'NeuropolisManager-win-x64'
archive=dist.with_suffix('.zip')
lab=task/'lab'
def digest(data):
    return hashlib.sha256(data).hexdigest()
def safe(path):
    assert path.is_relative_to(task) and path.resolve()==path
    for p in (path,*path.parents):
        if p.exists():
            assert not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return path
def check(condition,label):
    if not condition:raise ValueError(label)
with safe(archive).open('rb') as f:
    archive_hash=hashlib.file_digest(f,'sha256').hexdigest()
check(archive_hash==json.loads((build/'build.json').read_text('utf-8-sig'))['zip_sha256'],'build digest')
check(archive_hash==(build/(archive.name+'.sha256')).read_text().split()[0],'archive sidecar')
files={p.relative_to(dist).as_posix():digest(safe(p).read_bytes()) for p in dist.rglob('*') if p.is_file()}
manifest=(dist/'SHA256SUMS.txt').read_text('utf-8-sig')
listed={line[66:]:line[:64] for line in manifest.splitlines()}
check(len(files)==len(listed)+1 and set(files)==set(listed)|{'SHA256SUMS.txt'},'complete internal manifest')
check(all(h==files[p] for p,h in listed.items()),'file hash')
with zipfile.ZipFile(archive) as z:
    names=[n for n in z.namelist() if not n.endswith('/')]
    check(len(set(n.casefold() for n in names))==len(files)==len(names),'case collisions or unlisted files')
    check(all(digest(z.read(dist.name+'/'+n))==h for n,h in files.items()),'extracted tree')
    check(not any(Path(n).name.lower() in ('qa.cjs','runner.cjs') for n in names),'QA leaked to release')
check(json.loads((dist/'resources/app/package.json').read_text())['main']=='main.cjs','package entry')
desktop=repo/'Manager_Ultra_LLM/Desktop'
for name,h in files.items():
    if name.startswith('resources/app/'):
        check(h==digest((desktop/name.removeprefix('resources/app/')).read_bytes()),'source '+name)
safe(task/'package.json').write_text(json.dumps(dict(zip_sha256=archive_hash,files=files,entry='main.cjs',qa_in_zip=False),indent=2),encoding='utf8')
print('Exact x64 ZIP:',len(files),'members, no qa.cjs or runner.cjs, main.cjs and UI checked, SHA256',archive_hash)
shutil.copytree(dist,safe(lab))
app=lab/'resources/app'
pkg=safe(app/'package.json')
meta=json.loads(pkg.read_text())
meta['main']='probe.cjs'
pkg.write_text(json.dumps(meta,ensure_ascii=False),encoding='utf8')
safe(app/'probe.cjs').write_text('require("../../../tools/probe.cjs");\n',encoding='utf8')
baseline=(task/'inputs/runner.cjs').read_text('utf-8')
assert baseline==(desktop/'qa/runner.cjs').read_text('utf-8')
diff=repo/'_transfer/Codex/CODEX-UL-MGUI-04-REVIEW-FIX-20261211-001/tools/resize-proposal.diff'
lines=diff.read_text('utf-8').splitlines()[3:]
before='\n'.join(s[1:] for s in lines if s.startswith((' ','-')))
after='\n'.join(s[1:] for s in lines if s.startswith((' ','+')))
assert baseline.count(before)==1
safe(task/'inputs/proposal.cjs').write_text(baseline.replace(before,after),encoding='utf8')
print('Experimental harness in lab only. Input for the proposal reproduced from the pinned hunk.')
