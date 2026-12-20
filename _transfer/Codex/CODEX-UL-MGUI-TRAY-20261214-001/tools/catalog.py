"""Create the same synthetic CLI contract as the packaged-core suite. No model data."""
from pathlib import Path
import sys
t=Path(__file__).resolve().parents[1]
assert t == Path.cwd().resolve()/'Test/CODEX-UL-MGUI-TRAY-20261214-001'
sys.path.insert(0,str(Path.cwd()/'Manager_Ultra_LLM'))
from test_colibri2_runner import CLI_CONTRACT_SOURCE
engine=t/'fixture/engine'
catalog=t/'fixture/catalog'
assert not (t/'fixture').exists()
(engine/'c').mkdir(parents=True)
for marker in ('ULTRA-CONTROL.py', 'c/openai_server.py'):
    (engine/marker).touch()
(engine/'c/version.py').write_text("__version__='2.1.0'",'utf8')
(engine/'c/coli').write_text("import sys\nprint('colibri 2.1.0' if '--version' in sys.argv else "
    "'serve --ctx --port --model')\nsys.exit(0)\n"+CLI_CONTRACT_SOURCE,'utf8')
model=catalog/'Empty-fixture'/'qa.colibri'
model.mkdir(parents=True)
(model/'config.json').write_text('{}','ascii')
print('Synthetic CLI and catalog ready. No Colibri runtime or weights in fixture.')
