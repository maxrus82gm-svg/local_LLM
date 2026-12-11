"""Materialize the verified base application and overlay only the corrective tests and fixture."""
from pathlib import Path
import hashlib,json,subprocess
root=Path.cwd().resolve()
task=Path(__file__).resolve().parent
assert task.is_relative_to(root/'Test')
dest=task/'oracle-base'
head='44c064f4e735319ae3d402a83711a43869728ce8'
files=subprocess.check_output(['git','ls-tree','-r','--name-only','-z',head,'--','Manager_Ultra_LLM','Client_Ultra_LLM']).decode().split('\0')
overlay={'Client_Ultra_LLM/offline_stream_host.py','Client_Ultra_LLM/test_browser_telemetry_source.mjs',
         'Client_Ultra_LLM/test_manager_telemetry.py','Manager_Ultra_LLM/test_engine_telemetry.py',
         'Manager_Ultra_LLM/Desktop/qa/observation.test.cjs'}
snapshot={}
for rel in sorted(set(filter(None,files))|overlay):
    target=dest/rel
    assert target.resolve()==target and target.is_relative_to(task)
    target.parent.mkdir(parents=True,exist_ok=True)
    data=(root/rel).read_bytes() if rel in overlay else subprocess.check_output(['git','show',head+':'+rel])
    target.write_bytes(data)
    snapshot[rel]=dict(from_working_tests=rel in overlay,sha256=hashlib.sha256(data).hexdigest())
(task/'base-replay.json').write_text(json.dumps(snapshot,indent=2),encoding='utf-8')
print(head,len(snapshot),'base files with',len(overlay),'test-only overlays')
