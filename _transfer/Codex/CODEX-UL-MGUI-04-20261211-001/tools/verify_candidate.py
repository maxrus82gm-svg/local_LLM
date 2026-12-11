"""Reconcile both extracted distributions, their ZIPs and the canonical inputs."""
import hashlib, json, pathlib, runpy, sys, zipfile, struct
from pathlib import Path
root=Path.cwd()
manager=root/'Manager_Ultra_LLM'
desktop=manager/'Desktop'
runtime=runpy.run_path(str(manager/'manager_release.py'))['RUNTIME']
def sha(data):return hashlib.sha256(data).hexdigest()
def digest(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def require(ok,where):
    if not ok:raise ValueError(where)
def check(path,arch):
    dist=path/('NeuropolisManager-win-'+arch)
    meta=json.loads((path/'build.json').read_text('utf-8-sig'))
    package=dist.with_suffix('.zip')
    require(digest(package)==meta['zip_sha256'],'zip')
    files={p.relative_to(dist).as_posix():p for p in dist.rglob('*') if p.is_file()}
    with zipfile.ZipFile(package) as z:
        names=[i.filename for i in z.infolist() if not i.is_dir()]
        require(sorted(names)==sorted(dist.name+'/'+f for f in files),'archive membership')
        for f,p in files.items():
            require(sha(z.read(dist.name+'/'+f))==digest(p),f)
    manifest=files.pop('SHA256SUMS.txt')
    lines=manifest.read_text('utf8').splitlines()
    require(sorted(lines)==sorted(digest(p)+'  '+f for f,p in files.items()),'file manifest')
    sources={}
    for name in runtime+('setup_preflight.py',):
        sources['resources/python/core/'+name]=manager/name
    for p in (desktop/'core').glob('*.py'):
        sources['resources/python/core/'+p.name]=p
    for name in files:
        if name.startswith('resources/app/'):
            sources[name]=desktop/name.removeprefix('resources/app/')
    for name in ('Install-Shortcut.cmd','Create-DesktopShortcut.ps1'):
        sources[name]=desktop/name
    for name,p in sources.items():
        require(files[name].read_bytes()==p.read_bytes(),name)
    require(files['resources/python/python313._pth'].read_bytes()==b'python313.zip\n.\ncore\n','isolated search path')
    for exe in ['NeuropolisManager.exe','resources/python/python.exe']:
        b=files[exe].read_bytes()
        offset=struct.unpack_from('<L',b,60)[0]
        require(struct.unpack_from('<H',b,offset+4)[0]==dict(x64=0x8664,arm64=0xaa64)[arch],exe)
    require(not any(f.endswith(('.key','.pem','.sqlite3','.pyc')) or f.endswith('/manager.json') for f in files),'private material')
    return dict(architecture=arch,zip_sha256=digest(package),bytes=package.stat().st_size,
                members=len(files)+1,manifest_sha256=digest(manifest),python=meta['python'],
                electron=meta['electron'],python_archive=meta['python_sha256'],electron_archive=meta['electron_sha256'],
                application={p.relative_to(root).as_posix():digest(p) for p in sources.values()})
a,b=check(Path(sys.argv[1]),'x64'),check(Path(sys.argv[2]),'arm64')
require(a['application']==b['application'],'architecture drift')
print(json.dumps(dict(status='PASS',packages=[a,b]),indent=2))
