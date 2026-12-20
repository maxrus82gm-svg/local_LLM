"""Windows probes for the packaged shell. Send events only to our own HWNDs."""
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import sys
import time

user = c.WinDLL("user32", use_last_error=True)
kernel = c.WinDLL("kernel32", use_last_error=True)
shell = c.WinDLL("shell32", use_last_error=True)
callback = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
user.EnumWindows.argtypes = [callback, w.LPARAM]
user.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
user.GetForegroundWindow.restype = w.HWND
user.FindWindowW.restype = w.HWND
user.FindWindowW.argtypes = [w.LPCWSTR, w.LPCWSTR]
user.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user.GetClassNameW.argtypes = user.GetWindowTextW.argtypes = [w.HWND, w.LPWSTR, c.c_int]
user.IsWindowVisible.argtypes = user.IsZoomed.argtypes = user.IsIconic.argtypes = [w.HWND]
kernel.GetProcessId.argtypes = kernel.CloseHandle.argtypes = [w.HANDLE]
kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
kernel.GetExitCodeProcess.argtypes = [w.HANDLE, c.POINTER(w.DWORD)]
kernel.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]


class Icon(c.Structure):
    _fields_ = [('size', w.DWORD), ('hwnd', w.HWND), ('id', w.UINT), ('guid', c.c_byte * 16)]


class NotifyIconData(c.Structure):
    _fields_ = [('size', w.DWORD), ('hwnd', w.HWND), ('id', w.UINT),
                ('flags', w.UINT), ('message', w.UINT), ('icon', w.HICON),
                ('tip', w.WCHAR * 128), ('state', w.DWORD), ('mask', w.DWORD),
                ('info', w.WCHAR * 256), ('version', w.UINT), ('title', w.WCHAR * 64),
                ('infoFlags', w.DWORD), ('guid', c.c_byte * 16), ('balloon', w.HICON)]


class Execute(c.Structure):
    _fields_ = [('size', w.DWORD), ('mask', w.ULONG), ('hwnd', w.HWND),
                ('verb', w.LPCWSTR), ('file', w.LPCWSTR), ('args', w.LPCWSTR),
                ('directory', w.LPCWSTR), ('show', c.c_int), ('instance', w.HANDLE),
                ('list', c.c_void_p), ('class_name', w.LPCWSTR), ('key', w.HKEY),
                ('hotkey', w.DWORD), ('icon', w.HANDLE), ('process', w.HANDLE)]


def require(value, message):
    if not value:
        raise AssertionError(message)
    return value


def wait(check, reason, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        time.sleep(.04)
    raise AssertionError("Deadline: " + reason)


def owner(hwnd):
    pid = w.DWORD()
    user.GetWindowThreadProcessId(hwnd, c.byref(pid))
    return pid.value


def windows(pid):
    result = []

    @callback
    def visit(hwnd, unused):
        if owner(hwnd) == pid:
            name, title = c.create_unicode_buffer(256), c.create_unicode_buffer(256)
            user.GetClassNameW(hwnd, name, 256)
            user.GetWindowTextW(hwnd, title, 256)
            result.append((hwnd, name.value, 'Нейрополис' in title.value, bool(user.IsWindowVisible(hwnd))))
        return True

    require(user.EnumWindows(visit, 0), "Cannot enumerate windows")
    return result


def icon_ids(host):
    # Electron's Windows NotifyIconHost starts its process-local icon IDs at 2.
    result = []
    for number in range(2, 18):
        icon, rect = Icon(c.sizeof(Icon), host, number), w.RECT()
        hr = shell.Shell_NotifyIconGetRect(c.byref(icon), c.byref(rect))
        if hr >= 0:
            result.append(number)
    return result


class Launch:
    def __init__(self, path, dist):
        self.target, self.dist = path, dist
        request = Execute(c.sizeof(Execute), 0x40 | 0x100 | 0x400, None, "open",
                          str(path), None, str(dist), 1)
        require(shell.ShellExecuteExW(c.byref(request)) and request.process, "Shell launch failed")
        self.handle = request.process
        self.pid = kernel.GetProcessId(self.handle)
        image, size = c.create_unicode_buffer(32768), w.DWORD(32768)
        require(kernel.QueryFullProcessImageNameW(self.handle, 0, image, c.byref(size)) and
                Path(image.value) == dist / 'NeuropolisManager.exe', "Unexpected application image")

    def running(self):
        return kernel.WaitForSingleObject(self.handle, 0) == 258

    def wait_exit(self):
        require(kernel.WaitForSingleObject(self.handle, 15000) == 0, "Process did not exit")
        code = w.DWORD()
        require(kernel.GetExitCodeProcess(self.handle, c.byref(code)) and code.value == 0, "Abnormal exit")

    def release(self):
        kernel.CloseHandle(self.handle)

    def attach(self, visible=True):
        def ready():
            require(self.running(), "Packaged app exited early")
            rows = windows(self.pid)
            frames = [h for h, cls, title, shown in rows if title and shown == visible]
            hosts = [h for h, cls, title, visible in rows if cls == 'Electron_NotifyIconHostWindow']
            if frames and hosts:
                require(len(frames) == len(hosts) == 1, "Duplicate window or host")
                self.hwnd, self.host = frames[0], hosts[0]
                return True
        wait(ready, "native window and tray", 35)
        self.icons = icon_ids(self.host)
        # Windows runners without Explorer can still drive the pinned
        # Electron 45 native callback. Report shell registration separately.
        self.icon = self.icons[0] if self.icons else 3
        print("Attached", self.pid, self.hwnd, self.host, self.icons, flush=True, file=sys.stderr)

    def post(self, hwnd, message, value=0, param=0):
        require(self.running() and owner(hwnd) == self.pid, "Invalid process or HWND")
        require(user.PostMessageW(hwnd, message, value, param), "Window message rejected")

    def notify(self, event):
        # Native Electron callback, not a physical mouse click. See notify_icon_host.cc.
        self.post(self.host, 0x8001, self.icon, event)

    def menu(self, action, headers=None):
        self.notify(0x204)
        def popup():
            return next((h for h, cls, title, visible in windows(self.pid)
                         if h != self.hwnd and visible and cls == 'Chrome_WidgetWin_1'
                         and user.GetForegroundWindow() == h), None)
        hwnd = wait(popup, 'Electron tray menu')
        # A visible popup precedes installation of the menu key handler.
        time.sleep(.25)
        print('Menu', action, hwnd, 'focus', owner(user.GetForegroundWindow()) == self.pid, flush=True)
        # Only End is independent of the disabled status rows. Measure the
        # traversal in an isolated traced copy before driving the real link.
        if action == "quit":
            keys = [0x23]
        else:
            require(action in ("open", "hide") and headers in (0, 2), "Unverified menu route")
            keys = [0x24] + [0x28] * (headers + int(action == "hide"))
        require(popup() == hwnd, "Popup lost focus")
        for key in keys + [13]:
            scan = user.MapVirtualKeyW(key, 0) << 16
            flags = scan | 1 | (0 if key == 13 else 0x1000000)
            self.post(hwnd, 0x100, key, flags)
            if key != 13:
                self.post(hwnd, 0x101, key, flags | 0xc0000000)
        wait(lambda: not self.running() or not user.IsWindowVisible(hwnd), 'menu close')

    def check(self, visible, maximized=False):
        wait(lambda: not self.running() or bool(user.IsWindowVisible(self.hwnd)) == visible,
             "show" if visible else "hide")
        if visible:
            wait(lambda: not user.IsIconic(self.hwnd) and bool(user.IsZoomed(self.hwnd)) == maximized,
                 "restore normal/maximized placement")
            if self.icons:
                wait(lambda: user.GetForegroundWindow() == self.hwnd, 'focus on restored window')
        rows = windows(self.pid)
        frames = [h for h, cls, title, shown in rows if title]
        hosts = [h for h, cls, title, shown in rows if cls == 'Electron_NotifyIconHostWindow']
        registered = icon_ids(self.host)
        verify(self.running(), self.hwnd, frames, visible, bool(user.IsWindowVisible(self.hwnd)),
               hosts == [self.host], registered, self.icons)
        return dict(pid=self.pid, hwnd=self.hwnd, host=self.host, visible=visible,
                    foreground=user.GetForegroundWindow() == self.hwnd,
                    maximized=bool(user.IsZoomed(self.hwnd)), registered=registered)

    def repeat(self, count):
        others = [Launch(self.target, self.dist) for _ in range(count)]
        try:
            for other in others:
                require(other.pid != self.pid, "Invalid secondary process handle")
                other.wait_exit()
            return [other.pid for other in others]
        finally:
            for other in others:
                other.release()

    def recreate(self):
        if self.icons:
            # Remove only this test process's own transient icon, then deliver
            # the real Windows message to its notification host only.
            require(self.running() and owner(self.host) == self.pid, "Lost native host")
            icon = NotifyIconData(c.sizeof(NotifyIconData), self.host, self.icon)
            require(shell.Shell_NotifyIconW(2, c.byref(icon)), "Test icon removal failed")
            wait(lambda: not icon_ids(self.host), "test icon disappearance")
        self.post(self.host, require(user.RegisterWindowMessageW('TaskbarCreated'), "No event"))
        if self.icons:
            wait(lambda: icon_ids(self.host) == self.icons, "tray icon restoration")


def verify(alive, hwnd, frames, expected, actual, one_host, icons, original, exiting=False):
    if exiting:
        require(not alive and not frames and not icons, "Shell hung on exit")
        return
    require(alive, "Shell exited on close")
    require(frames == [hwnd], "Duplicate or replaced window")
    require(actual == expected, "Wrong window visibility")
    require(one_host and icons == original and len(icons) <= 1, "Duplicate or missing tray")


def negatives():
    cases = [
        ("Shell exited on close", [False, 1, [], False, False, False, [], [3]]),
        ("Wrong window visibility", [True, 1, [1], True, False, True, [3], [3]]),
        ("Duplicate or replaced window", [True, 1, [1, 2], True, True, True, [3], [3]]),
        ("Duplicate or missing tray", [True, 1, [1], True, True, True, [3, 4], [3]]),
        ("Shell hung on exit", [True, 1, [1], True, True, True, [3], [3], True])
    ]
    for reason, inputs in cases:
        try:
            verify(*inputs)
        except AssertionError as exc:
            require(str(exc) == reason, "Wrong negative oracle")
        else:
            raise AssertionError("Missed control: " + reason)
    return [reason for reason, inputs in cases]


def probe_menu(dist, output):
    """Measure keyboard traversal before exercising the untouched ZIP via .lnk."""
    import shutil
    import tempfile

    root = Path(tempfile.mkdtemp(prefix="menu-probe-", dir=output.parent))
    fixture = root / "app"
    profile = root / "profile"
    profile.mkdir()
    trace = profile / "menu.jsonl"
    report = output.parent / "tray-menu-probe-results.json"
    log = dict(status="FAIL", scope="instrumented copy only", actions=[])
    original = os.environ["NEUROPOLIS_DEV_PROFILE"]
    app = None

    def read_trace():
        if not trace.exists():
            return []
        # A writer may be between the JSON record and its newline.
        data = trace.read_bytes().split(b"\n")[:-1]
        return [json.loads(line) for line in data]

    def select(action, headers=None):
        index = len(log["actions"])
        row = dict(requested=action, headers=headers)
        log["actions"].append(row)
        app.menu(action, headers)
        wait(lambda: len(read_trace()) > index, "tray action callback")
        entries = read_trace()
        require(len(entries) == index + 1 and entries[index]["pid"] == app.pid,
                "Duplicate or foreign tray callback")
        row.update(entries[index])
        print("TRAY_PROBE", json.dumps(row), flush=True)
        return row["action"]

    try:
        # Never modify the relocated app, its link, or its smoke profile.
        shutil.copytree(dist, fixture)
        resources = fixture / "resources" / "app"
        package = resources / "package.json"
        metadata = json.loads(package.read_text(encoding="utf-8-sig"))
        require(metadata["main"] == "main.cjs", "Unknown entrypoint")
        metadata["main"] = "tray_menu_probe.cjs"
        shutil.copyfile(Path(__file__).with_name(metadata["main"]), resources / metadata["main"])
        package.write_text(json.dumps(metadata), encoding="utf8")
        os.environ["NEUROPOLIS_DEV_PROFILE"] = str(profile)
        app = Launch(fixture / "NeuropolisManager.exe", fixture)
        app.attach()
        log["start"] = app.check(True)
        app.repeat(2)
        app.check(True)
        app.post(app.hwnd, 0x112, 0xf030)
        app.check(True, True)
        app.post(app.hwnd, 0x10)
        app.check(False)
        app.repeat(3)
        app.check(True, True)
        app.post(app.hwnd, 0x112, 0xf020)
        app.check(False)
        app.recreate()
        app.notify(0x203)
        app.check(True, True)

        # A: the exact Home + Down x3 + Enter from #224. With native AX off
        # the two disabled headers are skipped and traversal wraps to Open.
        actual = select("hide", 2)
        require(actual in ("hide", "open"), "Unexpected legacy selection")
        headers = 2 if actual == "hide" else 0
        log["legacy"] = app.check(actual == "open", True)
        log["headers"] = headers
        if actual == "hide":
            require(select("open", headers) == "open", "Legacy Open mismatch")
            app.check(True, True)

        # B: verify each command by its actual callback AND native effect.
        require(select("hide", headers) == "hide", "Hide callback mismatch")
        log["hidden"] = app.check(False)
        require(select("open", headers) == "open", "Open callback mismatch")
        log["shown"] = app.check(True, True)
        require(select("quit") == "quit", "Quit callback mismatch")
        app.wait_exit()
        verify(app.running(), app.hwnd, windows(app.pid), False, False, False,
               icon_ids(app.host), app.icons, exiting=True)
        require(len(read_trace()) == len(log["actions"]), "Extra tray callback")
        log.update(status="PASS", explicit_exit=0)
        return headers
    except Exception as exc:
        log["failure"] = type(exc).__name__
        if app and app.running() and hasattr(app, "host"):
            try:
                app.menu("quit")
                app.wait_exit()
                log["cleanup"] = "explicit exit after failure"
            except Exception:
                log["cleanup"] = "check owned process"
        raise
    finally:
        os.environ["NEUROPOLIS_DEV_PROFILE"] = original
        if app:
            app.release()
        report.write_text(json.dumps(log, indent=2), encoding="utf8")


def exercise(path, dist, output):
    link = path.suffix.lower() == '.lnk'
    require(Path(os.environ['NEUROPOLIS_DEV_PROFILE']).resolve().is_dir(), 'Missing isolated profile')
    log = dict(status='FAIL', launch='lnk' if link else 'exe', cycles=[], negative=negatives(),
               input='Targeted Win32 events, physical mouse NOT RUN')
    if link:
        log["verified_menu_headers"] = probe_menu(dist, output)
    first = Launch(path, dist)
    try:
        log['initial_pid'] = first.pid
        first.attach()
        if user.FindWindowW('Shell_TrayWnd', None):
            require(len(first.icons) == 1, 'Explorer present but icon not registered')
        log['start'] = first.check(True)
        log['shell_registration'] = 'PASS' if first.icons else 'NOT RUN: no shell rectangle'
        log['visible_repeat'] = first.repeat(2)
        first.check(True)
        if link:
            first.post(first.hwnd, 0x112, 0xf030)  # SC_MAXIMIZE
            first.check(True, True)
        else:
            # A maximized window alone misses the normal-size focus regression.
            first.post(first.hwnd, 0x112, 0xf020)
            first.check(False)
            first.notify(0x203)
            log['normal_restore'] = first.check(True)
        for i in range(10 if link else 1):
            step = dict(hide=['close', 'minimize', 'menu'][i % 3],
                        restore=['relaunch', 'double-click', 'menu'][i % 3])
            log['cycles'].append(step)
            if step['hide'] == 'close':
                first.post(first.hwnd, 0x10)
            elif step['hide'] == 'minimize':
                first.post(first.hwnd, 0x112, 0xf020)
            else:
                first.menu('hide', log["verified_menu_headers"])
            step['hidden'] = first.check(False)
            if i == 1:
                first.recreate()
                step['TaskbarCreated'] = 'removed and restored' if first.icons else 'event only'
            if step['restore'] == 'relaunch':
                step['secondary_exit_zero'] = first.repeat(3 if i == 0 else 1)
            elif step['restore'] == 'double-click':
                first.notify(0x203)
            else:
                first.menu('open', log["verified_menu_headers"])
            step['shown'] = first.check(True, link)
            print('cycle', i+1, step['hide'], step['restore'], step['shown'], flush=True)
        first.menu('quit')
        first.wait_exit()
        verify(first.running(), first.hwnd, windows(first.pid), False, False, False,
               icon_ids(first.host), first.icons, exiting=True)
        if link:
            log['cold_burst'] = cold_burst(path, dist)
        log.update(status='PASS', explicit_exit=0)
    except Exception as exc:
        log['failure'] = str(exc)
        if first.running() and hasattr(first, 'host'):
            try:
                first.menu('quit')
                first.wait_exit()
                log['cleanup'] = 'explicit exit after failure'
            except Exception:
                log['cleanup'] = 'check owned process'
        raise
    finally:
        first.release()
        output.write_text(json.dumps(log, indent=2), encoding='utf8')


def cold_burst(path, dist):
    # No wait for ready between launches. Any of them may acquire the lock.
    apps = []
    try:
        for _ in range(3):
            apps.append(Launch(path, dist))
        def primary():
            active = [p for p in apps if p.running()]
            require(active, 'No surviving shell')
            return active[0] if len(active) == 1 else None
        winner = wait(primary, 'single primary after rapid startup', 35)
        for app in apps:
            if app is not winner:
                app.wait_exit()
        winner.attach()
        result = winner.check(True)
        require(result['visible'] and not result['maximized'], 'Bad fresh window')
        winner.menu('quit')
        winner.wait_exit()
        return dict(launches=[p.pid for p in apps], primary=result, exited=3)
    finally:
        for app in apps:
            app.release()


def owned_window(pid, dist, action):
    """Only for the separately launched, private integration profile."""
    app = Launch.__new__(Launch)
    app.pid = pid
    kernel.OpenProcess.restype = w.HANDLE
    app.handle = require(kernel.OpenProcess(0x101000, False, pid), "Missing owned application")
    try:
        image, size = c.create_unicode_buffer(32768), w.DWORD(32768)
        require(kernel.QueryFullProcessImageNameW(app.handle, 0, image, c.byref(size)) and
                Path(image.value) == dist / 'NeuropolisManager.exe', "Unexpected application image")
        app.attach(visible=action == 'hide')
        if action == 'hide':
            app.post(app.hwnd, 0x10)
        elif action == 'restore':
            app.notify(0x203)
        elif action == 'link':
            app.dist = dist
            app.target = Path(os.environ['NEUROPOLIS_DEV_PROFILE']).parent / 'Нейрополис Manager.lnk'
            app.repeat(1)
        else:
            raise ValueError('Unknown action')
        print(json.dumps(app.check(action != 'hide')))
    finally:
        app.release()


if __name__ == '__main__':
    if sys.argv[1] == '--integration':
        owned_window(int(sys.argv[2]), Path(sys.argv[3]).resolve(), sys.argv[4])
    else:
        exercise(*(Path(arg).resolve() for arg in sys.argv[1:]))
