"""Run with packaged Python -I -B. No paths, account identifiers or credentials in output."""

import ctypes as c
from pathlib import Path
import sys
import traceback

out, mode = Path(sys.argv[1]).absolute(), sys.argv[2]
out.mkdir()
if mode == 'baseline':
    sys.path.insert(0, str(Path(sys.argv[3]).resolve()))
stage = 'imports'
try:
    import private_profile as pp
    import desktop_host as host
    if mode == "baseline":
        assert Path(pp.__file__).resolve().parent == Path(sys.argv[3]).resolve()
    if mode == 'baseline':
        # Observe the actual descriptor at the historical decision point. Report
        # only comparisons and flag categories, never SDDL, identities or paths.
        original = pp.Profile.verify
        def trace(self, path, directory=False):
            sd, text = c.c_void_p(), c.c_wchar_p()
            n = self.native
            rc = n.a.GetNamedSecurityInfoW(str(path), 1, 5, None, None, None, None, c.byref(sd))
            try:
                if not rc and n.a.ConvertSecurityDescriptorToStringSecurityDescriptorW(
                        sd, 1, 5, c.byref(text), None):
                    owner, _, acl = text.value.partition('D:')
                    print('historical descriptor', 'directory', directory,
                          'owner_literal_match', owner == 'O:' + self.sid,
                          'owner_admin_group', owner == 'O:BA',
                          'protected', acl.startswith('P'), 'aces', acl.count('('),
                          'literal_user_ace', ';;;'+self.sid+')' in acl, flush=True)
                else:
                    print('descriptor query failed', rc, flush=True)
            finally:
                if text:
                    n.k.LocalFree(c.cast(text, c.c_void_p))
                if sd:
                    n.k.LocalFree(sd)
            return original(self, path, directory)
        pp.Profile.verify = trace
    if mode == 'baseline':
        import subprocess
        import re
        # Exact historical stdin path in a fresh child using the same isolated
        # interpreter. Only frame numbers and allowlisted categories can leave it.
        home = out/'child'
        home.mkdir()
        script = ("import sys,runpy;sys.path.insert(0,sys.argv.pop(1));"
                  "runpy.run_module('desktop_host',run_name='__main__')")
        child = subprocess.run([sys.executable,'-I','-B','-c',script,sys.path[0],home,'worker'],
                               input=b'{"v":1,"op":"read"}\n',capture_output=True,timeout=50)
        if child.returncode == 0:
            import json
            assert json.loads(child.stdout)['state'] == 'stopped'
        print('historical child exit',child.returncode,
              'private_acl',b'private_acl' in child.stderr,
              'frame lines',re.findall(rb', line ([0-9]+)',child.stderr),flush=True)
    stage = 'profile'
    p = pp.Profile(out)
    stage = 'read'
    assert host.dispatch(p, dict(v=1, op='read'))['state'] == 'stopped'
    stage = 'lock'
    with host.lock(p, 'probe.lock') as acquired:
        assert acquired
    stage = 'write'
    p.write('probe.json', {})
    stage = 'reopen'
    assert pp.Profile(out).json('probe.json') == {}
    print(mode, 'native profile read/lock/write/reopen PASS', flush=True)
except Exception as exc:
    frames = [(Path(f.filename).name, f.name, f.lineno) for f in traceback.extract_tb(exc.__traceback__)]
    print(mode, stage, type(exc).__name__, getattr(exc,'winerror',None), frames, flush=True)
    if mode != 'baseline' or stage == "imports":
        sys.exit(1)
    # Historical result is comparative evidence. Candidate tests remain mandatory.
    print('baseline native FAIL', flush=True)

if mode == 'baseline':
    pp.Profile.verify = original

# Exercise the exact historical verifier with real Windows binary descriptors.
# Substitute descriptor retrieval only, never modify a user's token or filesystem ACL.
from private_profile import Profile, NativeWindows, Rejected
native = NativeWindows()
print('elevated', bool(c.windll.shell32.IsUserAnAdmin()), flush=True)
class Descriptor:
    def __init__(self, value):
        self.value = value
    def __getattr__(self, name):
        return getattr(native.a, name)
    def GetNamedSecurityInfoW(self, *args):
        assert native.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(self.value,1,args[-1],None)
        return 0
class Api:
    k = native.k
obj = Profile.__new__(Profile)
obj.native = Api()
for name, sid, expected in [('ordinary','S-1-5-21-111-222-333-1001',True),
                             ('system_alias','S-1-5-18',True),
                             ('administrator_rid','S-1-5-21-111-222-333-500',True),
                             ('other_owner','S-1-5-21-111-222-333-1001',False)]:
    obj.sid = sid
    owner = 'BA' if name=='other_owner' else sid
    obj.native.a = Descriptor(f'O:{owner}D:P(A;OICI;FA;;;{sid})(A;OICI;FA;;;SY)')
    try:
        obj.verify(out, directory=True)
        allowed = True
    except Rejected:
        allowed = False
    print(mode, name, 'allowed', allowed, 'expected', expected, flush=True)
    if mode!='baseline' or '--strict' in sys.argv:
        assert allowed == expected

if mode != 'baseline':
    obj.sid = 'S-1-5-21-111-222-333-1001'
    for label, acl in [
        ('null', 'NO_ACCESS_CONTROL'), ('empty', 'P'),
        ('unprotected', '(A;OICI;FA;;;{u})'),
        ('extra', 'P(A;OICI;FA;;;{u})(A;OICI;FA;;;WD)'),
        ('deny', 'P(D;OICI;FA;;;{u})(A;OICI;FA;;;{u})'),
        ('inherit_only', 'P(A;OICIIO;FA;;;{u})'),
        ('partial', 'P(A;OICI;FR;;;{u})'),
        ('no_user', 'P(A;OICI;FA;;;SY)'),
    ]:
        obj.native.a = Descriptor('O:'+obj.sid+'D:'+acl.format(u=obj.sid))
        try:
            obj.verify(out, directory=True)
        except Rejected:
            print(label, 'rejected')
        else:
            raise AssertionError(label)
