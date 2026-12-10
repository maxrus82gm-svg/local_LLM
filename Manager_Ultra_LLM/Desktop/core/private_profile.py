"""Windows per-user material. Create the private directory with its DACL in place."""
import ctypes as c
from ctypes import wintypes as w
import json
import os
import msvcrt
from contextlib import contextmanager
import secrets
import time

from setup_preflight import checked_stat, local_path, reject_duplicates, Rejected
from windows_process import NativeWindows, read_shared_text


class Attributes(c.Structure):
    _fields_ = [('size', w.DWORD), ('descriptor', c.c_void_p), ('inherit', w.BOOL)]


def _check(ok, reason="private_acl"):
    if not ok:
        raise Rejected(reason)


def validate_descriptor(api, sd, sid, directory):
    # Compare native SIDs and masks. SDDL abbreviations depend on the machine.
    ptr = c.c_void_p
    def numeric(p):
        value = w.LPWSTR()
        _check(p and api.a.ConvertSidToStringSidW(p, c.byref(value)))
        try:
            return value.value
        finally:
            api.k.LocalFree(c.cast(value, ptr))

    a = api.a
    owner, acl = ptr(), ptr()
    present, default = w.BOOL(), w.BOOL()
    control, revision = w.WORD(), w.DWORD()
    _check(a.GetSecurityDescriptorOwner(sd, c.byref(owner), c.byref(default)))
    _check(numeric(owner) == sid, 'private_acl_owner')
    _check(a.GetSecurityDescriptorControl(sd, c.byref(control), c.byref(revision)))
    _check(not directory or control.value & 0x1000, 'private_acl_inheritance')
    _check(a.GetSecurityDescriptorDacl(sd, c.byref(present), c.byref(acl), c.byref(default)))
    _check(present.value and acl.value and a.IsValidAcl(acl), 'private_acl_missing')
    # ACL.AceCount at offset 4. Only ordinary effective ACCESS_ALLOWED_ACE.
    count = w.WORD.from_address(acl.value + 4).value
    granted = False
    for i in range(count):
        ace = ptr()
        _check(a.GetAce(acl, i, c.byref(ace)))
        kind, flags = c.string_at(ace, 2)
        _check(kind == 0 and not flags & ~0x13, 'private_acl_flags')
        _check(w.DWORD.from_address(ace.value + 4).value == 0x1f01ff, 'private_acl_mask')
        who = numeric(ptr(ace.value + 8))
        _check(who in (sid, 'S-1-5-18'), 'private_acl_grant')
        if who == sid:
            _check(not directory or flags & 3 == 3, 'private_acl_inheritance')
            granted = True
    _check(granted, 'private_acl_grant')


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

    @contextmanager
    def security(self):
        n = self.native
        sd = c.c_void_p()
        sddl = f'O:{self.sid}D:P(A;OICI;FA;;;{self.sid})(A;OICI;FA;;;SY)'
        _check(n.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl, 1, c.byref(sd), None))
        try:
            yield Attributes(c.sizeof(Attributes), sd, False)
        finally:
            n.k.LocalFree(sd)

    def _create(self):
        n = self.native
        with self.security() as sa:
            if not n.k.CreateDirectoryW(str(self.root), c.byref(sa)):
                _check(c.get_last_error() == 183)

    def create_file(self, path):
        # Elevated tokens may default to a group owner. Supply the user at creation.
        create = self.native.k.CreateFileW
        create.restype = w.HANDLE
        with self.security() as sa:
            h = create(str(path), 0xC0000000, 7, c.byref(sa), 1, 0x80, None)
        if h == c.c_void_p(-1).value:
            raise c.WinError(c.get_last_error())
        try:
            return msvcrt.open_osfhandle(h, os.O_RDWR | os.O_BINARY)
        except Exception:
            self.native.close(h)
            raise

    def verify(self, path, directory=False):
        info = checked_stat(path, directory)
        _check(directory or info.st_nlink == 1)
        n = self.native
        sd = c.c_void_p()
        # OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, SE_FILE_OBJECT
        _check(n.a.GetNamedSecurityInfoW(str(path), 1, 5, None, None, None, None, c.byref(sd)) == 0)
        try:
            validate_descriptor(n, sd, self.sid, directory)
        finally:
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
            with os.fdopen(self.create_file(tmp), 'wb') as f:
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
