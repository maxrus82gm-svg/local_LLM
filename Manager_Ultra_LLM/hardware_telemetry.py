"""Read-only Windows hardware sources. All values use explicit SI or byte units."""
import ctypes as c
from ctypes import wintypes as w
from functools import lru_cache
import math
import os
import re
import threading
import time
import uuid

from resource_policy import pdh_gauges


@lru_cache(maxsize=1)
def cpu_description():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
        name = winreg.QueryValueEx(key, 'ProcessorNameString')[0].strip()
    k = c.WinDLL('kernel32', use_last_error=True)
    size = w.DWORD()
    k.GetLogicalProcessorInformationEx(0, None, c.byref(size))
    cores = None
    if 0 < size.value < 2**24:
        buf = c.create_string_buffer(size.value)
        if k.GetLogicalProcessorInformationEx(0, buf, c.byref(size)):
            pos = count = 0
            while pos + 8 <= size.value:
                length = w.DWORD.from_buffer(buf, pos + 4).value
                if length < 8 or pos + length > size.value:
                    break
                count += 1
                pos += length
            if pos == size.value:
                cores = count
    return dict(model=name, physical_cores=cores, logical_threads=k.GetActiveProcessorCount(0xffff))


class CPU:
    def __init__(self):
        self.previous = None

    def __call__(self):
        idle, kernel, user = (c.c_uint64() for _ in range(3))
        if not c.windll.kernel32.GetSystemTimes(c.byref(idle), c.byref(kernel), c.byref(user)):
            raise OSError('system_times')
        point = idle.value, kernel.value + user.value
        percent = None
        if self.previous:
            elapsed = point[1] - self.previous[1]
            rest = point[0] - self.previous[0]
            if elapsed > 0 and 0 <= rest <= elapsed:
                percent = round(100 * (elapsed - rest) / elapsed, 2)
        self.previous = point
        return dict(**cpu_description(), utilization_pct=percent)


class AdapterDesc(c.Structure):
    _fields_ = [('name', c.c_wchar * 128), ('vendor', w.UINT), ('device', w.UINT),
                ('subsystem', w.UINT), ('revision', w.UINT), ('dedicated', c.c_size_t),
                ('system', c.c_size_t), ('shared', c.c_size_t), ('luid', c.c_uint64),
                ('flags', w.UINT)]


def com(obj, index, result, *args):
    method = c.cast(obj, c.POINTER(c.POINTER(c.c_void_p))).contents[index]
    return c.WINFUNCTYPE(result, c.c_void_p, *args)(method)


def properties(luid):
    """WDDM adapter PCI address, independent of display order."""
    class Open(c.Structure):
        _fields_ = [('luid', c.c_uint64), ('handle', w.UINT)]
    class Query(c.Structure):
        _fields_ = [('handle', w.UINT), ('kind', w.UINT), ('data', c.c_void_p), ('size', w.UINT)]
    arg = Open(luid)
    driver = c.windll.gdi32
    if driver.D3DKMTOpenAdapterFromLuid(c.byref(arg)):
        return None, None
    try:
        flags = w.UINT()
        tq = Query(arg.handle,15,c.addressof(flags),c.sizeof(flags))
        kind = flags.value if driver.D3DKMTQueryAdapterInfo(c.byref(tq)) == 0 else None
        pci = (w.UINT*3)()
        q = Query(arg.handle,6,c.addressof(pci),c.sizeof(pci))
        if driver.D3DKMTQueryAdapterInfo(c.byref(q)) == 0 and pci[0]<=255 and pci[1]<=31 and pci[2]<=7:
            return tuple(pci), kind
        return None, kind
    finally:
        driver.D3DKMTCloseAdapter(c.byref(w.UINT(arg.handle)))
    return None


def adapters():
    iid = uuid.UUID('770aae78-f26f-4dba-a829-253c83d1b387').bytes_le
    factory = c.c_void_p()
    if c.windll.dxgi.CreateDXGIFactory1(iid, c.byref(factory)) != 0:
        raise OSError('dxgi_factory')
    result = []
    try:
        index = 0
        while True:
            adapter = c.c_void_p()
            hr = com(factory, 12, w.LONG, w.UINT, c.POINTER(c.c_void_p))(factory,index,c.byref(adapter))
            if hr & 0xffffffff == 0x887a0002:
                break
            if hr:
                raise OSError('dxgi_enum')
            index += 1
            try:
                desc = AdapterDesc()
                if com(adapter,10,w.LONG,c.POINTER(AdapterDesc))(adapter,c.byref(desc)):
                    raise OSError('dxgi_description')
                if not desc.flags & 3:  # exclude remote and software adapters
                    result.append((desc.luid, desc.name, desc.dedicated, desc.shared))
            finally:
                com(adapter,2,w.ULONG)(adapter)
    finally:
        com(factory,2,w.ULONG)(factory)
    return result


def nvidia():
    """Join vendor readings only by PCI address, never by enumeration order."""
    result = {}
    try:
        lib = c.WinDLL('nvml.dll', winmode=0x800)  # System32
        if lib.nvmlInit_v2():
            return result
        try:
            count = w.UINT()
            if lib.nvmlDeviceGetCount_v2(c.byref(count)):
                return result
            for index in range(count.value):
                handle = c.c_void_p()
                pci = c.create_string_buffer(128)
                if (lib.nvmlDeviceGetHandleByIndex_v2(index,c.byref(handle)) or
                    lib.nvmlDeviceGetPciInfo_v3(handle,pci)):
                    continue
                uid = c.create_string_buffer(96)
                temp = w.UINT()
                utilization = (w.UINT*2)()
                busid = pci.value.decode('ascii')
                match = re.fullmatch(r'0+:([0-9a-f]+):([0-9a-f]+)\.([0-7])',busid,re.I)
                if not match:
                    continue
                key = tuple(int(v,16) for v in match.groups())
                memory = (c.c_uint64*3)()
                allocated = lib.nvmlDeviceGetMemoryInfo(handle,c.byref(memory)) == 0
                result[key] = dict(vram_total_bytes=memory[0] if allocated else None,
                    vram_free_bytes=memory[1] if allocated else None,vram_used_bytes=memory[2] if allocated else None,
                    uuid=None if lib.nvmlDeviceGetUUID(handle,uid,len(uid)) else uid.value.decode('ascii'),
                    temperature_c=None if lib.nvmlDeviceGetTemperature(handle,0,c.byref(temp)) else temp.value,
                    utilization_pct=None if lib.nvmlDeviceGetUtilizationRates(handle,utilization) else utilization[0])
        finally:
            lib.nvmlShutdown()
    except (OSError, AttributeError, UnicodeError):
        pass
    return result


def graphics():
    devices = adapters()
    vendor = nvidia()
    paths = {k:r'\GPU Adapter Memory(*)'+'\\'+v for k,v in (
        ('dedicated_used_bytes','Dedicated Usage'),('shared_used_bytes','Shared Usage'))}
    try:
        samples = pdh_gauges(paths)
    except OSError:
        samples = []
    gauges = {}
    for key, instance, value in samples:
        match = re.fullmatch(r'luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)',instance,re.I)
        if match and value is not None and math.isfinite(value) and value >= 0:
            luid = int(match[1],16)<<32 | int(match[2],16)
            gauges.setdefault((luid,key),[]).append(int(value))
    engines = {}
    if any(properties(luid)[0] not in vendor for luid,*_ in devices):
        try:
            rates = pdh_gauges({'load':r'\GPU Engine(*)\Utilization Percentage'}, .25)
        except OSError:
            rates = []
        for _, name, value in rates:
            match = re.search(r'luid_0x([0-9a-f]+)_0x([0-9a-f]+)_phys_(\d+)_eng_(\d+)_',name,re.I)
            if match and value is not None and math.isfinite(value) and value>=0:
                lid = int(match[1],16)<<32 | int(match[2],16)
                engine = match[3], match[4]
                counter = engines.setdefault(lid,{})
                counter[engine] = counter.get(engine,0.)+value
    rows = []
    device_ids = set()
    for luid,name,total,shared_limit in devices:
        pci, kind = properties(luid)
        if kind is not None and (kind & 0x44 or not kind & (1|0x800)):
            continue  # WDDM software, indirect display or non-rendering adapter
        nv = vendor.get(pci,{})
        device_id = nv.get('uuid') or ('pci-%02x:%02x.%x' % pci if pci else f'luid-{luid:016x}')
        if device_id in device_ids or not name.strip():
            # A partial list would undercount the Manager total.
            return None
        device_ids.add(device_id)
        row = dict(windows_luid=f'{luid:016x}',device_id=device_id, id_scope='hardware' if nv.get('uuid') else ('bus_location' if pci else 'windows_session'),
                   name=name, dedicated_total_bytes=total, shared_limit_bytes=shared_limit,
                   utilization_pct=nv.get('utilization_pct'), temperature_c=nv.get('temperature_c'))
        for key in paths:
            values = gauges.get((luid,key),[])
            row[key] = values[0] if len(values)==1 else None
        row['utilization_source'] = 'NVML' if row['utilization_pct'] is not None else None
        if row['utilization_pct'] is None and engines.get(luid):
            row['utilization_pct'] = min(100, round(max(engines[luid].values()),2))
            row['utilization_source'] = 'WDDM.busiest_engine'
        used = row['dedicated_used_bytes']
        row['dedicated_free_bytes'] = total-used if used is not None and used<=total else None
        row.update(vram_total_bytes=nv.get('vram_total_bytes'),vram_used_bytes=nv.get('vram_used_bytes'),
                   vram_free_bytes=nv.get('vram_free_bytes'))
        rows.append(row)
    return rows


class Source:
    """Lazy single flight per source. Readers never wait for OS or driver I/O."""
    interval = 3
    ttl = 15
    def __init__(self, reader, name):
        self.reader, self.name = reader, name
        self.lock = threading.Lock()
        self.pending = False
        self.started = -math.inf
        self.data = self.sample = self.utc = None
        self.state = 'unknown'

    def collect(self, start, stamp):
        try:
            data = self.reader()
            state = 'unknown' if data is None else 'live'
        except Exception:
            data, state = None, 'unavailable'
        with self.lock:
            self.data, self.state, self.sample, self.utc = data,state,start,stamp
            self.pending = False

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            if not self.pending and now-self.started >= self.interval:
                self.pending = True
                self.started = now
                threading.Thread(target=self.collect,args=(now,time.time()),daemon=True,
                                 name='Manager '+self.name).start()
            age = None if self.sample is None else now-self.sample
            state = 'stale' if age is not None and age>self.ttl else self.state
            return dict(source=self.name,state=state,sampled_at=self.utc,ttl_s=self.ttl,
                        value=self.data if state=='live' else None)


cpu_source = Source(CPU(),'Windows.GetSystemTimes')
gpu_source = Source(graphics,'DXGI/WDDM/NVML')
