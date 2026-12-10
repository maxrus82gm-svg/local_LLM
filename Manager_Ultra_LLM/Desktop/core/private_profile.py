"""Windows per-user material. Create the private directory with its DACL in place."""
import ctypes as c
from ctypes import wintypes as w
import json
import os
import re
import secrets
import time

from setup_preflight import checked_stat, local_path, reject_duplicates, Rejected
from windows_process import NativeWindows, read_shared_text


class Attributes(c.Structure):
    _fields_ = [('size', w.DWORD), ('descriptor', c.c_void_p), ('inherit', w.BOOL)]


def _check(ok):
    if not ok:
        raise Rejected('private_acl')


class Profile:
    def __init__(self, parent):
        parent = local_path(str(parent))
        checked_stat(parent, True)
        self.root = parent / 'manager-core-v1'
        self.native = n = NativeWindows()
        with n.process(os.getpid()) as h:
            self.identity = n.identity(h)
        self.sid = self.identity['owner_sid']
        self._create()
        self.verify(self.root, directory=True)

    def _create(self):
        n = self.native
        sd = c.c_void_p()
        sddl = f'O:{self.sid}D:P(A;OICI;FA;;;{self.sid})(A;OICI;FA;;;SY)'
        _check(n.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, 1, c.byref(sd), None))
        try:
            sa = Attributes(c.sizeof(Attributes), sd, False)
            if not n.k.CreateDirectoryW(str(self.root), c.byref(sa)):
                _check(c.get_last_error() == 183)
        finally:
            n.k.LocalFree(sd)

    def verify(self, path, directory=False):
        info = checked_stat(path, directory)
        _check(directory or info.st_nlink == 1)
        n = self.native
        sd, text = c.c_void_p(), w.LPWSTR()
        # OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, SE_FILE_OBJECT
        _check(n.a.GetNamedSecurityInfoW(str(path), 1, 5, None, None, None, None, c.byref(sd)) == 0)
        try:
            _check(n.a.ConvertSecurityDescriptorToStringSecurityDescriptorW(
                sd, 1, 5, c.byref(text), None))
            owner, _, acl = text.value.partition('D:')
            _check(owner == 'O:' + self.sid and (not directory or acl.startswith('P')))
            flags, *aces = acl.split('(')
            _check(re.fullmatch('[PAI]*', flags) and aces)
            grants = set()
            for ace in aces:
                match = re.fullmatch(r'A;[OICD]*;FA;;;([^;)]+)\)', ace)
                _check(match and match[1] in (self.sid, 'SY'))
                grants.add(match[1])
            _check(self.sid in grants)
        finally:
            if text:
                n.k.LocalFree(c.cast(text, c.c_void_p))
            n.k.LocalFree(sd)
        return path

    def read(self, name):
        return self.verify(self.root / name).read_bytes()

    def json(self, name):
        text = read_shared_text(self.verify(self.root / name))
        return json.loads(text.removeprefix('\ufeff'), object_pairs_hook=reject_duplicates)

    def write(self, name, data):
        target = self.root / name
        if target.exists():
            self.verify(target)
        if not isinstance(data, bytes):
            data = (json.dumps(data, ensure_ascii=False, indent=2) + '\n').encode()
        tmp = self.root / (secrets.token_hex(16) + '.tmp')
        created = False
        try:
            with tmp.open('xb') as f:
                created = True
                self.verify(tmp)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            # External readers (including live config reload) can briefly hold
            # a handle without FILE_SHARE_DELETE. Never truncate the old file.
            deadline = time.monotonic() + 2
            while True:
                try:
                    os.replace(tmp, target)
                    break
                except OSError as exc:
                    if exc.winerror not in (5, 32, 33) or time.monotonic() >= deadline:
                        raise
                    time.sleep(.025)
        finally:
            if created:
                tmp.unlink(missing_ok=True)
        return target
