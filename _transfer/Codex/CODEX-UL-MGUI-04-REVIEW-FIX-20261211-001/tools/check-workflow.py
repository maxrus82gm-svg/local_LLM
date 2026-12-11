"""Verify that the offline job actually invokes the source Chrome scenario and propagates exit."""
import re,subprocess,sys
from pathlib import Path
path='.github/workflows/ultra-offline-ci.yml'
source=(Path(path).read_bytes() if len(sys.argv)==1 else subprocess.check_output(['git','show',sys.argv[1]+':'+path]))
workflow=source.decode().split('  source-windows:\n') if b'\r\n' not in source else source.decode().replace('\r\n','\n').split('  source-windows:\n')
assert len(workflow)==2
steps=re.split(r'^      - ',workflow[1],flags=re.M)[1:]
def step_for(script):
    command='          node Client_Ultra_LLM/'+script+'.mjs\n          exit $LASTEXITCODE'
    matched=[s for s in steps if command in s]
    assert len(matched)==1,script+' requires one executable step with propagated exit'
    assert 'continue-on-error' not in matched[0]
    assert '        if: \u0024{{ !cancelled() }}' in matched[0] and '        shell: pwsh' in matched[0]
for test in ('control_stream','stream_source','slots_source','independent_chats','studio_bridge','telemetry_source'):
    step_for('test_browser_'+test)
assert 'node Client_Ultra_LLM/test_browser_manager_telemetry.mjs' not in workflow[1]
print('Mandatory Windows Chrome steps: 6. Dedicated source GPU step executes Node and returns its exit code. HOME stays separate.')
