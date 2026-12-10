"""0D Windows ownership primitives; no PID-name based or remote process control.

Child creation is suspended until its handle is assigned to a kill-on-close job.
Only the newly created handle may be terminated if assignment/resume fails.
All later cleanup closes that owned job; no process-tree guessing is performed.
"""
from __future__ import annotations

from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import os
import socket
import subprocess


DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS = 30


def validate_process_inventory_timeout(value):
    if type(value) is not int or not 10 <= value <= 120:
        raise ValueError("process_inventory_timeout_seconds must be an integer from 10 to 120")
    return value


class WindowsError(RuntimeError):
    pass


class BasicLimit(c.Structure):
    _fields_ = [("ProcessTime", c.c_longlong), ("JobTime", c.c_longlong),
                ("LimitFlags", w.DWORD), ("MinWS", c.c_size_t), ("MaxWS", c.c_size_t),
                ("ActiveProcessLimit", w.DWORD), ("Affinity", c.c_size_t),
                ("PriorityClass", w.DWORD), ("SchedulingClass", w.DWORD)]


class ExtendedLimit(c.Structure):
    _fields_ = [("Basic", BasicLimit), ("Io", c.c_ulonglong * 6),
                ("ProcessMemoryLimit", c.c_size_t), ("JobMemoryLimit", c.c_size_t),
                ("PeakProcessMemoryUsed", c.c_size_t), ("PeakJobMemoryUsed", c.c_size_t)]


class MemoryStatus(c.Structure):
    _fields_ = [("length", w.DWORD), ("load", w.DWORD)] + [
        (name, c.c_ulonglong) for name in
        ("total", "available", "page_total", "page_available", "virtual", "virtual_available", "extended")]



def read_shared_text(path):
    """Read an atomic state snapshot without denying Windows rename/delete."""
    if os.name != "nt":
        return path.read_text(encoding="utf-8")
    import msvcrt
    k = c.WinDLL("kernel32", use_last_error=True)
    create = k.CreateFileW
    create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, c.c_void_p, w.DWORD, w.DWORD, w.HANDLE]
    create.restype = w.HANDLE
    h = create(str(path), 0x80000000, 7, None, 3, 0x80, None)
    if h in (None, c.c_void_p(-1).value):
        raise c.WinError(c.get_last_error())
    try:
        fd = msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY)
    except BaseException:
        k.CloseHandle.argtypes = [w.HANDLE]
        k.CloseHandle(h)
        raise
    with os.fdopen(fd, "r", encoding="utf-8") as stream:
        return stream.read()


class ProcessMemoryCounters(c.Structure):
    _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD)] + [
        (name, c.c_size_t) for name in (
            "PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
            "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage",
            "PagefileUsage", "PeakPagefileUsage", "PrivateUsage")]


class NativeWindows:
    def __init__(self, *, process_inventory_timeout_seconds=DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS):
        self.process_inventory_timeout_seconds = validate_process_inventory_timeout(process_inventory_timeout_seconds)
        if os.name != "nt":
            raise WindowsError("Windows only")
        self.k = c.WinDLL("kernel32", use_last_error=True)
        self.a = c.WinDLL("advapi32", use_last_error=True)
        self.psapi = c.WinDLL("psapi", use_last_error=True)
        def bind(dll, name, result, *args):
            fn = getattr(dll, name)
            fn.restype, fn.argtypes = result, list(args)
        bind(self.psapi, "GetProcessMemoryInfo", w.BOOL, w.HANDLE, c.POINTER(ProcessMemoryCounters), w.DWORD)
        bind(self.k, "CloseHandle", w.BOOL, w.HANDLE)
        bind(self.k, "LocalFree", w.HANDLE, w.HANDLE)
        bind(self.k, "CreateMutexW", w.HANDLE, c.c_void_p, w.BOOL, w.LPCWSTR)
        bind(self.k, "ReleaseMutex", w.BOOL, w.HANDLE)
        bind(self.k, "WaitForSingleObject", w.DWORD, w.HANDLE, w.DWORD)
        bind(self.k, "CreateEventW", w.HANDLE, c.c_void_p, w.BOOL, w.BOOL, w.LPCWSTR)
        bind(self.k, "OpenEventW", w.HANDLE, w.DWORD, w.BOOL, w.LPCWSTR)
        bind(self.k, "SetEvent", w.BOOL, w.HANDLE)
        bind(self.k, "CreateJobObjectW", w.HANDLE, c.c_void_p, w.LPCWSTR)
        bind(self.k, "OpenJobObjectW", w.HANDLE, w.DWORD, w.BOOL, w.LPCWSTR)
        bind(self.k, "TerminateJobObject", w.BOOL, w.HANDLE, w.UINT)
        bind(self.k, "SetInformationJobObject", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD)
        bind(self.k, "QueryInformationJobObject", w.BOOL, w.HANDLE, c.c_int,
             c.c_void_p, w.DWORD, c.POINTER(w.DWORD))
        bind(self.k, "AssignProcessToJobObject", w.BOOL, w.HANDLE, w.HANDLE)
        bind(self.k, "IsProcessInJob", w.BOOL, w.HANDLE, w.HANDLE, c.POINTER(w.BOOL))
        bind(self.k, "ResumeThread", w.DWORD, w.HANDLE)
        bind(self.k, "TerminateProcess", w.BOOL, w.HANDLE, w.UINT)
        bind(self.k, "OpenProcess", w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
        bind(self.k, "GetProcessId", w.DWORD, w.HANDLE)
        bind(self.k, "GetProcessTimes", w.BOOL, w.HANDLE,
             *([c.POINTER(w.FILETIME)] * 4))
        bind(self.k, "QueryFullProcessImageNameW", w.BOOL, w.HANDLE, w.DWORD,
             w.LPWSTR, c.POINTER(w.DWORD))
        bind(self.k, "GlobalMemoryStatusEx", w.BOOL, c.POINTER(MemoryStatus))
        bind(self.a, "OpenProcessToken", w.BOOL, w.HANDLE, w.DWORD, c.POINTER(w.HANDLE))
        bind(self.a, "GetTokenInformation", w.BOOL, w.HANDLE, c.c_int,
             c.c_void_p, w.DWORD, c.POINTER(w.DWORD))
        bind(self.a, "ConvertSidToStringSidW", w.BOOL, c.c_void_p, c.POINTER(w.LPWSTR))

    def checked(self, result, message):
        if not result:
            raise WindowsError(f"{message} (WinError {c.get_last_error()})")
        return result

    def close(self, handle):
        if handle:
            self.k.CloseHandle(handle)

    def alive(self, handle):
        return self.k.WaitForSingleObject(handle, 0) == 258

    @contextmanager
    def process(self, pid):
        if type(pid) is not int or pid <= 0:
            raise WindowsError("Invalid PID")
        handle = self.checked(self.k.OpenProcess(0x1000 | 0x100000, False, pid),
                              "Cannot query process")
        try:
            yield handle
        finally:
            self.close(handle)

    def sid(self, handle):
        token = w.HANDLE()
        self.checked(self.a.OpenProcessToken(handle, 8, c.byref(token)), "Cannot read owner token")
        try:
            needed = w.DWORD()
            self.a.GetTokenInformation(token, 1, None, 0, c.byref(needed))
            buf = c.create_string_buffer(needed.value)
            self.checked(self.a.GetTokenInformation(token, 1, buf, needed, c.byref(needed)),
                         "Cannot read token user")
            sid_pointer = c.cast(buf, c.POINTER(c.c_void_p))[0]
            value = w.LPWSTR()
            self.checked(self.a.ConvertSidToStringSidW(sid_pointer, c.byref(value)),
                         "Cannot format owner SID")
            try:
                return value.value
            finally:
                self.k.LocalFree(c.cast(value, w.HANDLE))
        finally:
            self.close(token)

    def identity(self, handle):
        if not self.alive(handle):
            raise WindowsError("Process has exited")
        times = [w.FILETIME() for _ in range(4)]
        self.checked(self.k.GetProcessTimes(handle, *(c.byref(t) for t in times)),
                     "Cannot read creation time")
        path, length = c.create_unicode_buffer(32768), w.DWORD(32768)
        self.checked(self.k.QueryFullProcessImageNameW(handle, 0, path, c.byref(length)),
                     "Cannot read executable path")
        return {"pid": int(self.k.GetProcessId(handle)),
                "created_filetime": times[0].dwHighDateTime << 32 | times[0].dwLowDateTime,
                "exe": path.value, "owner_sid": self.sid(handle)}

    @staticmethod
    def same(expected, observed):
        return (type(expected) is dict and type(observed) is dict
                and type(expected.get("pid")) is int and expected["pid"] > 0
                and type(expected.get("created_filetime")) is int and expected["created_filetime"] > 0
                and type(expected.get("exe")) is str and bool(expected["exe"])
                and type(expected.get("owner_sid")) is str and bool(expected["owner_sid"])
                and expected["pid"] == observed.get("pid")
                and expected["created_filetime"] == observed.get("created_filetime")
                and expected["exe"].casefold() == str(observed.get("exe", "")).casefold()
                and expected["owner_sid"] == observed.get("owner_sid"))

    def memory(self):
        info = MemoryStatus()
        info.length = c.sizeof(info)
        self.checked(self.k.GlobalMemoryStatusEx(c.byref(info)), "RAM telemetry unknown")
        return {"total_gib": info.total / 2**30, "free_gib": info.available / 2**30}

    def listeners(self, *, addresses=False):
        """IPv4 + IPv6 listening PID tables, including wildcard listeners."""
        dll = c.WinDLL("iphlpapi", use_last_error=True)
        query = dll.GetExtendedTcpTable
        query.argtypes = [c.c_void_p, c.POINTER(w.DWORD), w.BOOL, w.ULONG, c.c_int, w.ULONG]
        query.restype = w.DWORD
        rows = []
        for family, words, port_index, pid_index in ((2, 6, 2, 5), (23, 14, 5, 13)):
            size = w.DWORD()
            result = query(None, c.byref(size), False, family, 3, 0)
            if result != 122 or not size.value:
                raise WindowsError("TCP listener inventory unknown")
            buf = c.create_string_buffer(size.value)
            if query(buf, c.byref(size), False, family, 3, 0) != 0:
                raise WindowsError("TCP listener inventory changed/unavailable")
            count = c.cast(buf, c.POINTER(w.DWORD))[0]
            stride = words * 4
            if 4 + count * stride > size.value:
                raise WindowsError("Invalid listener inventory")
            for i in range(count):
                row = (w.DWORD * words).from_buffer(buf, 4 + i * stride)
                item = {"port": socket.ntohs(row[port_index] & 0xffff), "pid": int(row[pid_index])}
                if addresses:
                    raw = bytes(row)
                    item["address"] = (socket.inet_ntop(socket.AF_INET, raw[4:8]) if family == 2
                                       else socket.inet_ntop(socket.AF_INET6, raw[:16]))
                rows.append(item)
        return rows

    def job_pids(self, job):
        buf = c.create_string_buffer(8 + 128 * c.sizeof(c.c_size_t))
        self.checked(self.k.QueryInformationJobObject(job, 3, buf, c.sizeof(buf), None),
                     "Cannot enumerate owned job")
        assigned, count = (w.DWORD * 2).from_buffer(buf)
        if count > 128 or count != assigned:
            raise WindowsError("Unexpected owned process count")
        return list((c.c_size_t * count).from_buffer(buf, 8))

    @contextmanager
    def mutex(self, name):
        handle = self.checked(self.k.CreateMutexW(None, False, name), "Cannot open lifecycle mutex")
        acquired = False
        try:
            result = self.k.WaitForSingleObject(handle, 0)
            if result not in (0, 128):
                raise WindowsError("Colibri2 lifecycle already owned; no action")
            acquired = True
            yield
        finally:
            if acquired:
                self.k.ReleaseMutex(handle)
            self.close(handle)

    def event(self, name):
        handle = self.checked(self.k.CreateEventW(None, True, False, name), "Cannot create stop event")
        if c.get_last_error() == 183:
            self.close(handle)
            raise WindowsError("Session stop event already exists")
        return handle

    def signal_event(self, name):
        handle = self.checked(self.k.OpenEventW(2, False, name), "No owned supervisor stop event")
        try:
            self.checked(self.k.SetEvent(handle), "Cannot signal owned stop event")
        finally:
            self.close(handle)

    def job(self, name, private_limit_gib):
        handle = self.checked(self.k.CreateJobObjectW(None, name), "Cannot create owned job")
        if c.get_last_error() == 183:
            self.close(handle)
            raise WindowsError("Session job already exists")
        limits = ExtendedLimit()
        # KILL_ON_JOB_CLOSE | JOB_MEMORY | PRIORITY_CLASS; no breakaway allowed.
        limits.Basic.LimitFlags = 0x2000 | 0x20
        limits.Basic.PriorityClass = 0x4000  # BELOW_NORMAL_PRIORITY_CLASS
        if private_limit_gib is not None:
            if type(private_limit_gib) not in (int,float) or not 0<private_limit_gib<float('inf'):
                self.close(handle)
                raise WindowsError("Invalid configured job memory limit")
            limits.Basic.LimitFlags |= 0x200
            limits.JobMemoryLimit = int(private_limit_gib * 2**30)
        if not self.k.SetInformationJobObject(handle, 9, c.byref(limits), c.sizeof(limits)):
            self.close(handle)
            raise WindowsError("Cannot apply job limits; no child started")
        return handle

    def member(self, process_handle, job):
        value = w.BOOL()
        self.checked(self.k.IsProcessInJob(process_handle, job, c.byref(value)), "Cannot verify job member")
        return bool(value.value)

    def job_memory(self, name, gateway):
        """Query only an exact managed job anchored by its verified gateway."""
        from contextlib import ExitStack
        job = self.k.OpenJobObjectW(4, False, name)
        if not job:
            raise WindowsError("Session memory job unavailable")
        try:
            with ExitStack() as stack:
                pids = set(self.job_pids(job))
                if not pids or gateway["pid"] not in pids:
                    raise WindowsError("Gateway not in job")
                working = private = 0
                records = []
                for pid in sorted(pids):
                    handle = self.checked(self.k.OpenProcess(0x400 | 0x10 | 0x100000, False, pid),
                                          "Cannot open process for memory query")
                    stack.callback(self.close, handle)
                    identity = self.identity(handle)
                    if not self.member(handle, job) or identity["owner_sid"] != gateway["owner_sid"]:
                        raise WindowsError("Memory membership not verified")
                    if pid == gateway["pid"] and not self.same(gateway, identity):
                        raise WindowsError("Gateway identity changed")
                    counters = ProcessMemoryCounters()
                    counters.cb = c.sizeof(counters)
                    self.checked(self.psapi.GetProcessMemoryInfo(handle, c.byref(counters), counters.cb),
                                 "Cannot measure process memory")
                    working += counters.WorkingSetSize
                    private += counters.PrivateUsage
                    records.append(identity)
                if set(self.job_pids(job)) != pids or any(self.record_state(r) != "alive" for r in records):
                    raise WindowsError("Job membership changed while measuring")
                return {"ram_gib": round(working / 2**30, 3),
                        "private_commit_gib": round(private / 2**30, 3),
                        "process_count": len(records), "records": records}
        finally:
            self.close(job)

    def record_state(self, expected):
        """Differentiate a dead/reused PID from an inaccessible process."""
        if not self.same(expected, expected):
            return "unknown"
        handle = self.k.OpenProcess(0x1000 | 0x100000, False, expected["pid"])
        if not handle:
            return "gone" if c.get_last_error() == 87 else "unknown"
        try:
            result = self.k.WaitForSingleObject(handle, 0)
            if result == 0:
                return "gone"
            if result != 258:
                return "unknown"
            try:
                observed = self.identity(handle)
                if self.same(expected, observed):
                    return "alive"
                return "gone" if expected["created_filetime"] != observed["created_filetime"] else "unknown"
            except WindowsError:
                return "gone" if self.k.WaitForSingleObject(handle, 0) == 0 else "unknown"
        finally:
            self.close(handle)

    def session_pids(self, session):
        """Read session markers for corroboration, not authority to kill."""
        import re
        import json
        if not re.fullmatch(r"[a-f0-9]{32}", session):
            raise WindowsError("Invalid recovery session")
        script = (
            "$ErrorActionPreference='Stop';"
            "$ids=@(Get-CimInstance Win32_Process -ErrorAction Stop | "
            "Where-Object {($_.CommandLine -like ('*'+$env:UL_RECOVERY_SESSION+'*')) "
            "-or ($_.ExecutablePath -like ('*'+$env:UL_RECOVERY_SESSION+'*'))} | "
            "ForEach-Object {[int]$_.ProcessId});"
            "ConvertTo-Json -InputObject $ids -Compress"
        )
        env = {**os.environ, "UL_RECOVERY_SESSION": session}
        executable = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                                  "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
        result = subprocess.run([executable, "-NoLogo", "-NoProfile", "-NonInteractive",
                                 "-Command", script], env=env, capture_output=True,
                                text=True, timeout=self.process_inventory_timeout_seconds, check=True,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        ids = json.loads(result.stdout.strip())
        if type(ids) is not list or any(type(p) is not int or p <= 0 for p in ids):
            raise WindowsError("Session process inventory unknown")
        return set(ids)

    def recover_job(self, name, records):
        """Terminate the exact session job only with a verified member anchor."""
        handle = self.k.OpenJobObjectW(0x4 | 0x8, False, name)
        if not handle:
            if c.get_last_error() == 2:
                return True
            raise WindowsError("Cannot inspect recorded session job")
        try:
            pids = self.job_pids(handle)
            if not pids:
                return True
            anchored = False
            for record in records:
                if record["pid"] not in pids:
                    continue
                with self.process(record["pid"]) as process:
                    if self.same(record, self.identity(process)) and self.member(process, handle):
                        anchored = True
                        break
            if not anchored:
                raise WindowsError("Named job has no verified recorded member")
            self.checked(self.k.TerminateJobObject(handle, 1), "Cannot terminate recorded session job")
            try:
                return not self.job_pids(handle)
            except WindowsError:
                return False  # asynchronous exit; verify again on the next pass
        finally:
            self.close(handle)

    def terminate_record(self, record):
        """Retain and reverify the same Windows handle before fallback cleanup."""
        handle = self.checked(self.k.OpenProcess(0x1000 | 0x100000 | 1, False, record["pid"]),
                              "Cannot open recorded orphan")
        try:
            if not self.same(record, self.identity(handle)):
                raise WindowsError("Orphan identity changed; no termination")
            self.checked(self.k.TerminateProcess(handle, 1), "Cannot terminate recorded orphan")
            return self.k.WaitForSingleObject(handle, 500) == 0
        finally:
            self.close(handle)

    def spawn_contained(self, command, env, cwd, stdout, stderr, job, *, before_resume=None):
        """Create suspended, assign job, then resume. Never retry on ambiguity."""
        import _winapi
        import msvcrt
        startup = subprocess.STARTUPINFO()
        startup.dwFlags = subprocess.STARTF_USESTDHANDLES
        with open(os.devnull, "rb") as stdin:
            handles = [msvcrt.get_osfhandle(f.fileno()) for f in (stdin, stdout, stderr)]
            startup.hStdInput, startup.hStdOutput, startup.hStdError = handles
            startup.lpAttributeList = {"handle_list": handles}
            hp = ht = None
            try:
                for handle in handles:
                    os.set_handle_inheritable(handle, True)
                hp, ht, _, _ = _winapi.CreateProcess(
                    command[0], subprocess.list2cmdline(command), None, None, True,
                    0x4 | 0x08000000 | 0x200 | 0x4000, env, cwd, startup,
                )
                self.checked(self.k.AssignProcessToJobObject(job, hp), "Job assignment failed")
                record = self.identity(hp)
                if before_resume is not None:
                    before_resume(record)
                if self.k.ResumeThread(ht) == 0xFFFFFFFF:
                    raise WindowsError("Cannot resume owned gateway")
                return hp, record
            except Exception:
                # hp is solely the exact handle just returned by CreateProcess.
                # No PID lookup, image-name kill, or fallback to another target.
                if hp:
                    self.checked(self.k.TerminateProcess(hp, 1), "Cannot discard suspended child")
                    self.close(hp)
                raise
            finally:
                for handle in handles:
                    os.set_handle_inheritable(handle, False)
                self.close(ht)
