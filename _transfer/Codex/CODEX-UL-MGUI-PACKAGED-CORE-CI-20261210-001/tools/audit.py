import hashlib,io,json,sys,subprocess,urllib.request,zipfile,types
from pathlib import Path
t=Path(__file__).resolve().parent
def get(u):
    with urllib.request.urlopen(u,timeout=20) as r:return r.read()
def sha(b):return hashlib.sha256(b).hexdigest()
old=Path('_transfer/Codex/CODEX-UL-MGUI-03B2-03C-20261210-001')
raw=(old/'manifest.json').read_bytes()
assert sha(raw)=='62f70437d994d8dfd469148f62ff7b4c0c9ca6d3f7aede18832cdd0086b07d28'
for row in json.loads(raw)['files']:assert sha((old/row['path']).read_bytes())==row['sha256']
print('Prior transfer 79/79 PASS')
old=t.parent/old.name
for name in ['private_profile.py','desktop_host.py','desktop_setup.py','desktop_tls.py']:
    raw=subprocess.check_output(['git','show','HEAD:Manager_Ultra_LLM/Desktop/core/'+name])
    assert (old/'b3/NeuropolisManager-win-x64/resources/python/core'/name).read_bytes().replace(b'\r\n',b'\n')==raw
print('Historical modules identical to HEAD after EOL normalization')
for f in ['core-worker.cjs','ui/manager.js','qa/worker-recovery.cjs']:
    subprocess.run(['node','--check','Manager_Ultra_LLM/Desktop/'+f],check=True)
print('JS syntax PASS')
data=json.loads(get('https://pypi.org/pypi/PyYAML/6.0.2/json'))
item=next(x for x in data['urls'] if x['filename'].endswith('cp312-cp312-win_amd64.whl'))
b=get(item['url'])
assert sha(b)==item['digests']['sha256']
print(item['filename'],sha(b))
wheel=t/item['filename']
wheel.write_bytes(b)
sys.path.insert(0,str(wheel))
import yaml
wf=yaml.safe_load(Path('.github/workflows/manager-desktop-offline.yml').read_text('utf8'))
steps=wf['jobs']['desktop']['steps']
assert len([s for s in steps if s.get('id')=='reference212'])==1
for step in steps:
    if 'run' in step and ('profile_probe.py' in step['run'] or 'worker-recovery.cjs' in step['run']):
        subprocess.run(['pwsh','-NoProfile','-Command','[void][scriptblock]::Create([Console]::In.ReadToEnd())'],input=step['run'].encode(),check=True)
print('Workflow YAML and changed PowerShell syntax PASS')
