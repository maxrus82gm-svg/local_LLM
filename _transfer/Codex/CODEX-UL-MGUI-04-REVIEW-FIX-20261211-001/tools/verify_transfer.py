"""Read-only integrity check. Run from repository root with Python 3.12+ and -B."""
from pathlib import Path
import hashlib,json,stat,sys
base=Path(__file__).resolve().parents[1]
repo=Path.cwd()
def digest(data):return hashlib.sha256(data).hexdigest()
def fail(msg):raise SystemExit(msg)
def get(root,name):
    p=root/name
    if not p.is_relative_to(root) or '..' in p.parts or p.resolve()!=p:fail('unsafe '+name)
    return p.read_bytes()
raw=get(base,'manifest.json')
if len(sys.argv)>1 and digest(raw)!=sys.argv[1].lower():fail('manifest digest mismatch')
manifest=json.loads(raw)
paths={r['path'] for r in manifest['files']}
if len(paths)!=len(manifest['files']):fail('duplicate path')
if paths|{'manifest.json'}!={p.relative_to(base).as_posix() for p in base.rglob('*') if p.is_file()}:fail('inventory mismatch')
for r in manifest['files']:
    data=get(base,r['path'])
    if len(data)!=r['bytes'] or digest(data)!=r['sha256']:fail('packet mismatch '+r['path'])
source=get(base,'source.json')
if digest(source)!=manifest['source_manifest_sha256'] or digest(get(base,'application.patch'))!=manifest['tested_diff_sha256']:fail('provenance mismatch')
print('Packet PASS',len(paths),'files, manifest',digest(raw))
if len(sys.argv)>3 or (len(sys.argv)==3 and sys.argv[2]!='--registry-217'):fail('unexpected arguments')
published_registry=(len(sys.argv)==3)
count=normalized=alternate=0
for group in ('changed','dependencies','documents'):
    for r in json.loads(source)[group]:
        data=get(repo,r['path'])
        if digest(data)!=r['sha256']:
            actual=digest(data.replace(b'\r\n',b'\n'))
            if actual==r.get('lf_sha256'):
                normalized+=1
            elif published_registry and group=='documents' and r['path'].startswith('Documents/25_'):
                expected=json.loads(get(base,'WorkEvidence/handoff.json'))['registry_on_github_217']['with_exact_appendix_lf_sha256']
                if actual!=expected:fail('published registry mismatch')
                alternate+=1
            else:fail('source mismatch '+r['path'])
        count+=1
print('Checkout PASS',count,'entries, including',normalized,'EOL-only differences and',alternate,'verified registry revisions based on #217')
