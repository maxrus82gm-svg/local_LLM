"""Run once, preserve exact argv and both outputs. Called from the repository root."""
import datetime, hashlib, json, os, re, stat, subprocess, sys, time
from pathlib import Path
root = Path.cwd().resolve()
task = Path(__file__).resolve().parents[1]
assert root == Path(r'M:\GitHub\local_LLM') and task == root/'Test/CODEX-UL-MGUI-ELECTRON-RESIZE-20261212-001'
tag, *argv = sys.argv[1:]
assert re.fullmatch('[a-zA-Z0-9_-]+',tag) and argv
path = task/'logs'/tag
for p in (path.parent,task,*task.parents):
    assert not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
assert all(not path.with_suffix(ext).exists() for ext in ('.log','.json'))
env={k:os.environ[k] for k in ('TEMP','TMP','APPDATA','LOCALAPPDATA')}
for d in env.values():
    assert Path(d).resolve().is_relative_to(task)
os.environ['PYTHONUTF8']='1'
os.environ['PYTHONIOENCODING']='utf-8'
start=datetime.datetime.now(datetime.timezone.utc)
stamp=time.monotonic()
run={'name':tag,'utc':start.isoformat(),'argv':argv,'cwd':str(root),'env':dict(env,PYTHONDONTWRITEBYTECODE='1',PYTHONUTF8='1',PYTHONIOENCODING='utf-8')}
with path.with_suffix('.log').open('xb') as f:
    try:
        proc=subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT,check=False)
        rc=proc.returncode
    except OSError as exc:
        f.write(str(exc).encode())
        rc=127
data=path.with_suffix('.log').read_bytes()
run.update(exit=rc,duration_s=round(time.monotonic()-stamp,3),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
with path.with_suffix('.json').open('x',encoding='utf-8') as f:
    json.dump(run,f,ensure_ascii=False,indent=2)
print(tag,rc,run['duration_s'],'s',run['bytes'],'bytes')
print(data.decode('utf-8-sig',errors='replace')[-(1100 if rc else 240):].replace(str(root),'<ROOT>').strip())
sys.exit(rc)
