"""Materialize only the four files read by the offline reference probe, without Git writes."""
from pathlib import Path
import hashlib, json, subprocess, stat
t=Path(__file__).resolve().parents[1]
assert t==Path.cwd().resolve()/'Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001'
folder=t/'inputs/ref212'
for part in (folder.parent,*folder.parent.parents):
    assert not part.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
folder.mkdir()
sha='3ea018634bb57dd86551f421d3c9b017d5c5f4a2'
assert sha in Path('.github/workflows/manager-desktop-offline.yml').read_text('utf-8')
inputs=[]
for name in ['desktop_host','private_profile','desktop_setup','desktop_tls']:
    rel='Manager_Ultra_LLM/Desktop/core/'+name+'.py'
    b=subprocess.check_output(['git','--no-optional-locks','show',sha+':'+rel])
    (folder/(name+'.py')).write_bytes(b)
    inputs.append(dict(path=rel,bytes=len(b),sha256=hashlib.sha256(b).hexdigest()))
print(json.dumps(dict(commit=sha,inputs=inputs)))
