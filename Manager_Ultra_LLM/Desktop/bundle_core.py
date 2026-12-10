"""Build host only. Ship the same runtime closure as the standalone Manager."""
from pathlib import Path
import runpy
import sys


def bundle(target):
    desktop = Path(__file__).resolve().parent
    manager = desktop.parent
    release = runpy.run_path(str(manager / 'manager_release.py'))
    files = {name: (manager / name).read_bytes() for name in release['RUNTIME']}
    release['dependency_check'](files)
    files['setup_preflight.py'] = (manager / 'setup_preflight.py').read_bytes()
    for name in ('private_profile.py', 'desktop_tls.py', 'desktop_setup.py', 'desktop_host.py'):
        files[name] = (desktop / 'core' / name).read_bytes()
    core = target / 'core'
    core.mkdir()
    for name, data in files.items():
        if name.endswith('.py'):
            compile(data, name, 'exec')
        (core / name).write_bytes(data)
    # CPython embeddable distribution. No site, cwd, registry or PYTHONPATH.
    (target / 'python313._pth').write_bytes(b'python313.zip\n.\ncore\n')


if __name__ == '__main__':
    bundle(Path(sys.argv[1]))
