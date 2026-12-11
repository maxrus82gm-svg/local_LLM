"""Verify the independently built Client ZIP and the PYZ code used by the executable."""
import hashlib
import json
import marshal
from pathlib import Path
import sys
import types
import zipfile
from PyInstaller.archive.readers import CArchiveReader

directory = Path(sys.argv[1]).resolve()
source = Path('Client_Ultra_LLM')
archive = directory.with_suffix('.zip')
def sha(data):
    return hashlib.sha256(data).hexdigest()
files = {p.relative_to(directory).as_posix():p for p in directory.rglob('*') if p.is_file()}
with zipfile.ZipFile(archive) as z:
    archived = {entry.filename.replace('\\','/').removeprefix(directory.name+'/'):entry for entry in z.infolist() if not entry.is_dir()}
    assert len(archived)==len(z.infolist())-sum(item.is_dir() for item in z.infolist())
    assert files.keys()==archived.keys()
    for name,file in files.items():
        assert file.read_bytes()==z.read(archived[name]),name
for name in ['web_assets/client.js','web_assets/client.css','web_assets/index.html','Prepare-ClientPrivate.ps1']:
    assert (source/name).read_bytes()==(directory/'_internal'/name).read_bytes(),name
def canonical(code):
    if not isinstance(code,types.CodeType):
        return code
    return code.replace(co_filename='candidate',co_consts=tuple(map(canonical,code.co_consts)))
exe=CArchiveReader(str(directory/'UltraLLMClient.exe'))
pyz=exe.open_embedded_archive('PYZ.pyz')
for module,actual in [('live_client',pyz.extract('live_client')),('web_client',marshal.loads(exe.extract('web_client')))]:
    built=canonical(actual)
    expected=canonical(compile((source/(module+'.py')).read_bytes(),'candidate','exec',dont_inherit=True,optimize=0))
    assert built==expected,module
print(json.dumps(dict(status='PASS',members=len(files),assets=4,bytecode=['live_client','web_client'],
    zip_sha256=sha(archive.read_bytes()),bytes=archive.stat().st_size)))
