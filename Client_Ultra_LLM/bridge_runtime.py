"""Colibri Client Bridge v1 runtime. Same existing Client process, opt-in only."""
from concurrent.futures import ThreadPoolExecutor
import copy
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import stat
import threading
import time
import uuid

from bridge_core import (VERSION, RID, INSTANCE, ACTIVE, TERMINAL, BridgeError,
                         Journal, canonical, no_duplicates, private_path,
                         target_id, validate_request, usage)
from chat_client import ChatClientError, manager_open, stream_chat, cancel_chat, stream_guard
from live_client import load_profiles

MAX_BRIDGE_BODY = 9 * 1024 * 1024   # explicit HTTP safety bound, not token ceiling
DISCOVERY_NAME = "bridge-discovery.json"
TOKEN_NAME = "bridge-wua.token"
IDENTITY_NAME = "bridge-identity.json"
UNSUPPORTED = {k:"unsupported" for k in ("detached_generation","replay","model_control")}
TRANSPORT_FIELDS = ("request_bytes","history_messages","history_chars","message_chars",
                    "response_chars","stream_bytes","timeout_seconds")
SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}")


def _private_read(path):
    path = private_path(path)
    if not path.is_file():
        raise PermissionError("bridge private file unavailable")
    if os.name != "nt" and path.stat().st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        raise PermissionError("bridge private file permissions")
    return path.read_bytes()


def _set_new_file_owner(path):
    """Set only the owner of a just-created file to the current Windows user.

    Elevated tokens can default to Administrators as owner; Studio requires
    the actual user SID. Never grant an ACE or change existing file ACLs.
    """
    if os.name != "nt":
        return
    import ctypes as c
    from ctypes import wintypes as w
    kernel = c.WinDLL("kernel32", use_last_error=True)
    advapi = c.WinDLL("advapi32", use_last_error=True)
    kernel.GetCurrentProcess.argtypes = []
    kernel.GetCurrentProcess.restype = w.HANDLE
    kernel.CloseHandle.argtypes = [w.HANDLE]
    kernel.CloseHandle.restype = w.BOOL
    advapi.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, c.POINTER(w.HANDLE)]
    advapi.OpenProcessToken.restype = w.BOOL
    advapi.GetTokenInformation.argtypes = [w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD)]
    advapi.GetTokenInformation.restype = w.BOOL
    advapi.SetNamedSecurityInfoW.argtypes = [w.LPWSTR, c.c_int, w.DWORD,
                                           c.c_void_p, c.c_void_p, c.c_void_p, c.c_void_p]
    advapi.SetNamedSecurityInfoW.restype = w.DWORD
    token = w.HANDLE()
    if not advapi.OpenProcessToken(kernel.GetCurrentProcess(), 8, c.byref(token)):
        raise PermissionError("new_file_owner_failed")
    try:
        size = w.DWORD()
        advapi.GetTokenInformation(token, 1, None, 0, c.byref(size))
        if not 0 < size.value <= 65536:
            raise PermissionError("new_file_owner_failed")
        buffer = c.create_string_buffer(size.value)
        if not advapi.GetTokenInformation(token, 1, buffer, size, c.byref(size)):
            raise PermissionError("new_file_owner_failed")
        sid = c.cast(buffer, c.POINTER(c.c_void_p))[0]
        if not sid or advapi.SetNamedSecurityInfoW(str(path), 1, 1, sid, None, None, None):
            raise PermissionError("new_file_owner_failed")
    finally:
        kernel.CloseHandle(token)


def _private_create(path, data, *, current_owner=False):
    path = private_path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    # For strict Studio creation, establish the actual owner before writing
    # private content. The directory has already passed the full ACL check.
    try:
        with os.fdopen(fd, "wb") as out:
            if current_owner:
                _set_new_file_owner(path)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
    except Exception:
        # Only our O_EXCL-created file; never remove a pre-existing file.
        try:
            path.unlink()
        except OSError:
            pass
        raise


def _private_replace(path, data, *, current_owner=False):
    path = private_path(path)
    temp = path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    try:
        _private_create(temp, data, current_owner=current_owner)
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def _valid_text(value):
    return type(value) is str and 1 <= len(value) <= 256


def _safe_id(value):
    return type(value) is str and bool(SAFE_ID.fullmatch(value))


def _pos(value):
    return value if type(value) is int and value > 0 else None


def _ms(value):
    return value if type(value) in (int,float) and 0 <= value < float("inf") else None


def _limits(policy, engine, *, context=None):
    policy = policy if type(policy) is dict else {}
    engine = engine if type(engine) is dict else {}
    return {"context_tokens":_pos(engine.get("context_tokens")) or _pos(context),
            "max_output_tokens":_pos(engine.get("max_tokens")),
            **{("idle_timeout_seconds" if k=="timeout_seconds" else k):_pos(policy.get(k))
               for k in TRANSPORT_FIELDS}}


def _capabilities(chat, model):
    streaming = "supported" if chat.get("streaming") is True else "unknown"
    reasoning = "supported" if chat.get("reasoning_events") is True else "unknown"
    # Transport support is verified; actual model-specific controls are
    # conservative until verified. A known Qwen coder limitation is explicit.
    qwen = "qwen3-coder" in model.lower()
    return {"streaming":streaming,"reasoning_events":reasoning,"usage":"unknown",
            "thinking":"unsupported" if qwen else "unknown",
            "reasoning_effort":"unsupported" if qwen else "unknown",
            "max_output_tokens":"supported" if streaming=="supported" else "unknown",
            "system_role":"unsupported","tool_calling":"unsupported",
            "assistant_reasoning_input":"unknown","live_steering":"unsupported",**UNSUPPORTED}


def _launch():
    return {"actual_config_id":None,"actual_revision":None,"default_config_id":None,
            "default_revision":None,"hardware_profile_id":None,"configuration_lab":"unsupported"}


def _manager_snapshot(profile):
    # Existing credential/TLS transport; do not follow redirects or use system proxy.
    deadline = time.perf_counter() + 15
    with manager_open(profile, "/v1/snapshot", timeout=15) as response, stream_guard(response, deadline):
        raw = response.read(256 * 1024 + 1)
    if len(raw) > 256 * 1024:
        raise ChatClientError("invalid_snapshot",502)
    data = json.loads(raw)
    if (type(data) is not dict or data.get("schema") != "ultra.manager.live.v1"
            or data.get("source") != "LIVE_HOST" or data.get("manager_id") != profile["manager_id"]
            or data.get("viewer_id") != profile["client_id"]
            or data.get("admission_enabled") is not False or data.get("reservation_granted") is not False
            or type(data.get("slots")) is not list or type(data.get("memory")) is not dict):
        raise ChatClientError("invalid_snapshot",502)
    return data


def targets_from_snapshot(bridge_id, profile, data):
    """Only verified live/control mappings are offered; no guessed aliases."""
    control = data.get("control") or {}
    if type(control) is not dict or control.get("manager_id") != profile["manager_id"]:
        return []
    chat = data.get("chat") or {}
    if type(chat) is not dict:
        return []
    entries = {m["key"]:m for m in control.get("models", []) if type(m) is dict and _safe_id(m.get("key"))}
    defs = {s["slot_id"]:s for s in control.get("slots", []) if type(s) is dict and _safe_id(s.get("slot_id")) and s.get("authorized") is True}
    live = {s["slot_id"]:s for s in data["slots"] if type(s) is dict and _safe_id(s.get("slot_id"))}
    instances = [i for i in control.get("instances", []) if type(i) is dict and i.get("released") is False]
    targets = []
    for sid, definition in defs.items():
        slot = live.get(sid, {})
        identity = slot.get("instance_id")
        identity = identity if type(identity) is str and INSTANCE.fullmatch(identity) else None
        models = slot.get("models", [])
        models = [m for m in models if _safe_id(m)] if type(models) is list else []
        active = [i for i in instances if i.get("slot_id")==sid]
        active = active[0] if len(active)==1 and active[0].get("instance_id")==identity else None
        pairs = []
        if active is not None and _safe_id(active.get("model_key")) and _safe_id(active.get("model_id")):
            pairs.append((active["model_key"],active["model_id"],active))
        elif identity and identity.startswith("legacy-"):
            for model in models:
                keys = [k for k,m in entries.items() if type(m.get("api_ids")) is list and model in m["api_ids"]]
                if len(keys)==1:
                    pairs.append((keys[0],model,None))
        elif not identity:
            key = definition.get("model_key")
            entry = entries.get(key, {})
            ids = entry.get("api_ids", [])
            if type(ids) is list and len(ids)==1 and _safe_id(ids[0]):
                pairs.append((key,ids[0],None))
        for key, model, managed in pairs:
            caps = _capabilities(chat,model)
            actual = identity if model in models else None
            if (actual and slot.get("engine_state")=="ready" and slot.get("availability")=="ready_unreserved"
                    and (managed is None or managed.get("state")=="READY") and caps["streaming"]=="supported"):
                state = "READY"
            elif actual and slot.get("availability")=="busy":
                state = "BUSY"
            elif slot.get("engine_state")=="not_running" or (managed and managed.get("state") in ("STARTING","STOPPING","ERROR","STOPPED")):
                state = "NOT_READY"
            else:
                state = "UNKNOWN"
            mode = managed.get("mode") if managed else None
            label = entries.get(key,{}).get("name")
            targets.append({"target_id":target_id(bridge_id,profile["manager_id"],sid,key),
                            "bridge_id":bridge_id,"manager_id":profile["manager_id"],"slot_id":sid,
                            "model_key":key,"model_id":model,"instance_id":actual,
                            "model_revision":None,"display_name":label if _valid_text(label) else model,
                            "manager_name":profile.get("display_name") if _valid_text(profile.get("display_name")) else profile["manager_id"],
                            "status":state,"execution_mode":mode.upper() if mode in ("cpu","cuda") else None,
                            "engine":None,"engine_version":None,"capabilities":caps,
                            "limits":_limits(chat.get("transport_policy"),{},context=slot.get("context_tokens")),
                            "launch_configuration":_launch(),"allowed_operations":["chat"] if state=="READY" else []})
    # One stable target may not ambiguously identify multiple upstream IDs.
    counts = {t["target_id"]:sum(x["target_id"]==t["target_id"] for x in targets) for t in targets}
    return [t for t in targets if counts[t["target_id"]]==1]


def _error_from_manager(error, rid, *, seen_meta):
    reason = getattr(error,"reason","manager_connection_failed")
    code, status = {
        "instance_identity_mismatch":("stale_instance",409),
        "slot_chat_in_progress":("slot_busy",409),"slot_busy_or_unknown":("slot_busy",409),
        "stream_in_progress":("slot_busy",409),
        "model_not_running":("target_not_ready",409),"unknown_slot":("unknown_target",404),
        "slot_not_authorized":("forbidden",403),"stream_not_authorized":("forbidden",403),
        "thinking_not_supported":("unsupported_capability",422),
        "requested_output_exceeds_engine_limit":("output_limit",422),
        "invalid_messages":("invalid_request",400),"invalid_model_id":("invalid_request",400),
        "invalid_generation_options":("invalid_request",400),
        "stream_identity_mismatch":("identity_mismatch",503),
        "stream_sequence_mismatch":("protocol_error",503),"invalid_stream_event":("protocol_error",503),
        "stream_idle_timeout":("transport_timeout",503),"stream_cancelled":("cancel_not_confirmed",503),
        "stream_truncated":("protocol_error",503),
        "manager_connection_failed":("manager_unavailable",503),
    }.get(reason,("upstream_failed",503))
    if getattr(error,"status",None)==413:
        code,status="request_too_large",413
    # Only explicit Manager rejection before its stream begins proves that
    # inference did not start. Transport/EOF/cancel acknowledgement do not.
    definitive = not seen_meta and (reason in {"instance_identity_mismatch","slot_chat_in_progress",
                   "slot_busy_or_unknown","stream_in_progress","model_not_running","unknown_slot",
                   "slot_not_authorized","stream_not_authorized","thinking_not_supported",
                   "requested_output_exceeds_engine_limit","invalid_messages","invalid_model_id",
                   "invalid_generation_options","colibri_request_rejected"}
                   or getattr(error,"status",None) in (401,403,413))
    return BridgeError(code,status,request_id=rid,upstream_code=reason), "FAILED" if definitive else "UNKNOWN"


def _read_identity(path):
    value = json.loads(_private_read(path), object_pairs_hook=no_duplicates)
    if (type(value) is not dict or set(value) != {"bridge_id", "principal_id", "permissions"}
            or not all(type(value[k]) is str and RID.fullmatch(value[k]) for k in ("bridge_id", "principal_id"))
            or type(value["permissions"]) is not list
            or not all(x in ("read", "chat") for x in value["permissions"])
            or len(set(value["permissions"])) != len(value["permissions"])):
        raise PermissionError("invalid_bridge_identity")
    return value


class ClientBridge:
    def __init__(self, folder, *, snapshot=_manager_snapshot, stream=stream_chat, cancel=cancel_chat,
                 profiles=None, initial_permissions=("read", "chat"), current_owner=False,
                 clock=time.monotonic, catalog_budget=0.8, admission_budget=16.0,
                 poll_interval=5.0, snapshot_ttl=12.0, poll_stagger=0.05,
                 max_poll_workers=16):
        self.folder = Path(folder)
        self.current_owner = current_owner
        identity_path = private_path(self.folder / IDENTITY_NAME)
        if not identity_path.exists():
            _private_create(identity_path, canonical({"bridge_id":uuid.uuid4().hex,
                     "principal_id":uuid.uuid4().hex,"permissions":list(initial_permissions)}),
                            current_owner=self.current_owner)
        identity = _read_identity(identity_path)
        self.bridge_id,self.principal,self.permissions = identity["bridge_id"],identity["principal_id"],tuple(identity["permissions"])
        self.token_path = private_path(self.folder/TOKEN_NAME)
        if not self.token_path.exists():
            _private_create(self.token_path,secrets.token_urlsafe(48).encode("ascii"),
                            current_owner=self.current_owner)
        self._token()
        self.launch_id = uuid.uuid4().hex
        self.journal = Journal(self.folder)
        self._snapshot,self._stream,self._cancel = snapshot,stream,cancel
        self._profiles = profiles if profiles is not None else self._load_profiles
        self.lock = threading.RLock()
        self.catalog_lock = threading.RLock()
        self._changed = threading.Condition(self.catalog_lock)
        # Local profile/grant I/O only; reentrant for _sync_profiles.
        self._profile_lock = threading.RLock()
        self.active,self.targets,self.routes,self.manager_state = {},{},{},{}
        self.revision = self._revision([])
        self.discovery_path = self.folder/DISCOVERY_NAME
        self._clock = clock
        self._catalog_budget = catalog_budget
        self._admission_budget = admission_budget
        self._poll_interval = poll_interval
        self._snapshot_ttl = snapshot_ttl
        self._poll_stagger = poll_stagger
        self._max_workers = max_poll_workers
        self._pool = None
        self._poll_thread = None
        self._stop = threading.Event()
        self._closed = False
        self._config_ok = False
        self._configured = {}       # mid -> (immutable profile, signature, generation)
        self._generation = 0
        self._sequence = 0
        self._inflight = {}         # mid -> (generation, sequence); retained until worker exits
        self._completed = {}        # mid -> last successfully committed ticket (incl. failure)
        self._observed = {}         # conservative sample start, monotonic
        self._due = {}
        self._failures = {}
        self._known_targets = {}    # last confirmed IDs, internal only, for offline error mapping


    def _load_profiles(self):
        path = self.folder/"managers.json"
        return load_profiles(path) if path.is_file() else []

    def _token(self):
        token = _private_read(self.token_path).decode("ascii").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}",token):
            raise PermissionError("invalid bridge token")
        return token

    def publish(self, port):
        _private_replace(self.discovery_path,canonical({"bridge_id":self.bridge_id,
            "protocol_version":VERSION,"origin":"http://127.0.0.1:"+str(port),
            "credential_ref":TOKEN_NAME,"launch_identity":self.launch_id}),
            current_owner=self.current_owner)

    def unpublish(self):
        try:
            if json.loads(_private_read(self.discovery_path)).get("launch_identity")==self.launch_id:
                self.discovery_path.unlink()
        except (OSError,ValueError,AttributeError):
            pass

    def authorize(self, headers, permission):
        # No browser access, no CSRF fallback, no bearer in URL.
        if headers.get("Origin") or headers.get("Sec-Fetch-Site"):
            raise BridgeError("forbidden",403)
        values=headers.get_all("Authorization",[]) if hasattr(headers,"get_all") else [headers.get("Authorization","")]
        value=values[0] if len(values)==1 else ""
        try:
            valid=type(value) is str and value.isascii() and secrets.compare_digest(value,"Bearer "+self._token())
        except (OSError,ValueError,UnicodeError):
            raise BridgeError("internal_error",503) from None
        if not valid:
            raise BridgeError("unauthorized",401)
        # A durable identity/grant change must not leave cached permissions
        # usable by a new request. Re-open explicitly; never auto-elevate.
        try:
            identity = _read_identity(self.folder / IDENTITY_NAME)
        except (OSError, ValueError, TypeError, KeyError):
            raise BridgeError("forbidden",403) from None
        if (identity != {"bridge_id":self.bridge_id, "principal_id":self.principal,
                         "permissions":list(self.permissions)}
                or permission not in self.permissions):
            raise BridgeError("forbidden",403)

    @staticmethod
    def _revision(targets):
        return hashlib.sha256(canonical(targets)).hexdigest()

    def _catalog_view(self):
        """One v1 projection, including freshness and existing local claims.

        Caller holds catalog_lock; no network I/O while either lock is held.
        """
        now = self._clock()
        with self.lock:
            occupied = {}
            for active in self.active.values():
                t = active["target"]
                occupied.setdefault((t["manager_id"], t["slot_id"]), set()).add(t["instance_id"])
            targets = []
            for key in sorted(self.targets):
                t = copy.deepcopy(self.targets[key])
                mid = t["manager_id"]
                fresh = self._fresh_locked(mid, now)
                if not fresh:
                    # An expired observation cannot authorize a dispatch.
                    t["status"], t["allowed_operations"] = "UNKNOWN", []
                instances = occupied.get((mid, t["slot_id"]))
                if fresh and instances and t["status"] in ("READY", "UNKNOWN"):
                    # Exact instance: known local claim. A different instance on
                    # the same physical slot is uncertain until that claim ends.
                    t["status"] = ("BUSY" if t["instance_id"] is not None and
                                   instances == {t["instance_id"]} else "UNKNOWN")
                    t["allowed_operations"] = []
                targets.append(t)
            self.revision = self._revision(targets)
            return targets

    def _fresh_locked(self, mid, now=None):
        now = self._clock() if now is None else now
        stamp = self._observed.get(mid)
        return (self.manager_state.get(mid) == "online" and stamp is not None
                and 0 <= now-stamp < self._snapshot_ttl)

    def _drop_rows_locked(self, mid):
        for tid,t in list(self.targets.items()):
            if t["manager_id"] == mid:
                self.targets.pop(tid)
                self.routes.pop(tid, None)

    @staticmethod
    def _profile_signature(profile):
        # Private credential/CA bytes are never logged or published. Their
        # fingerprints detect same-path replacement as a new generation.
        parts = []
        for field in ("token_file", "ca_cert"):
            if field in profile:
                try:
                    with Path(profile[field]).open("rb") as stream:
                        raw = stream.read(256*1024+1)
                    if len(raw) > 256*1024:
                        raise ValueError("profile material too large")
                    parts.append((field, hashlib.sha256(raw).digest()))
                except (OSError,ValueError,TypeError):
                    parts.append((field,None))
        return tuple(parts)

    def _current_read_grant(self):
        # A retired poll worker must not reopen the private identity file.
        # The local-I/O fence in close() drains any read already in progress.
        if self._closed:
            return False
        with self._profile_lock:
            if self._closed:
                return False
            try:
                identity = _read_identity(self.folder / IDENTITY_NAME)
                return (not self._closed and identity == {"bridge_id":self.bridge_id,
                    "principal_id":self.principal,"permissions":list(self.permissions)}
                    and "read" in self.permissions)
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                return False

    def _sync_profiles(self):
        # Serialize local config reads, not network work. Health never waits
        # for this lock; workers re-read config before publishing.
        if self._closed:
            return
        with self._profile_lock:
            if self._closed:
                return
            try:
                ok = self._current_read_grant()
                profiles = ({p["manager_id"]: (copy.deepcopy(p), self._profile_signature(p))
                             for p in self._profiles()} if ok else {})
            except (OSError,ValueError,KeyError,TypeError,AttributeError):
                profiles,ok = {},False
            with self._changed:
                if self._closed:
                    return
                self._config_ok = ok
                for mid,old in list(self._configured.items()):
                    if mid not in profiles or profiles[mid] != old[:2]:
                        self._drop_rows_locked(mid)
                        self._configured.pop(mid)
                        for mapping in (self.manager_state,self._observed,self._due,
                                        self._failures,self._completed,self._known_targets):
                            mapping.pop(mid,None)
                for index,(mid,(profile,signature)) in enumerate(profiles.items()):
                    if mid not in self._configured:
                        self._generation += 1
                        self._configured[mid] = (profile,signature,self._generation)
                        self.manager_state[mid] = "pending"
                        self._due[mid] = self._clock() + (index % self._max_workers)*self._poll_stagger
                self._changed.notify_all()

    def _query(self, mid, profile, ticket):
        with self._changed:
            if self._closed:
                if self._inflight.get(mid)==ticket:
                    self._inflight.pop(mid)
                self._changed.notify_all()
                return
        began = self._clock()
        try:
            if not self._current_read_grant():
                raise ChatClientError("forbidden",403)
            data = self._snapshot(profile)
            state,rows = "online",targets_from_snapshot(self.bridge_id,profile,data)
        except ChatClientError as exc:
            state,rows = ("denied" if exc.status in (401,403) else "offline"),[]
        except Exception:
            # One malformed/unreachable producer must not poison its peers.
            state,rows = "offline",[]
        try:
            self._sync_profiles()
            # Protect against the durable Bridge grant being changed while a
            # snapshot was in flight. All HTTP routes also authorize afresh.
            permitted = self._current_read_grant()
        except Exception:
            permitted = False
        with self._changed:
            try:
                current = self._configured.get(mid)
                if self._closed or current is None or current[2] != ticket[0]:
                    return
                self._drop_rows_locked(mid)
                if not permitted:
                    state,rows = "denied",[]
                self.manager_state[mid] = state
                self._completed[mid] = ticket
                if state == "online":
                    self._observed[mid] = began
                    self._failures[mid] = 0
                    self._known_targets[mid] = {t["target_id"] for t in rows}
                    for t in rows:
                        if "chat" not in self.permissions:
                            t = {**t,"allowed_operations":[]}
                        self.targets[t["target_id"]] = t
                        self.routes[t["target_id"]] = current[0]
                    delay = self._poll_interval
                else:
                    self._observed.pop(mid,None)
                    if state == "denied":
                        self._known_targets.pop(mid,None)
                    n = min(4,self._failures.get(mid,0)+1)
                    self._failures[mid] = n
                    delay = min(60.0,self._poll_interval*2**n)
                # Independent due times; no all-Manager refresh barrier.
                skew = int(hashlib.sha256(mid.encode()).hexdigest()[:4],16)/65535
                self._due[mid] = self._clock() + delay + skew*self._poll_interval*0.2
            finally:
                if self._inflight.get(mid) == ticket:
                    self._inflight.pop(mid)
                self._changed.notify_all()

    def _schedule_locked(self, selected=None, *, force=False):
        if self._closed:
            return {}
        now = self._clock()
        ids = ([selected] if selected in self._configured else []) if selected is not None else sorted(
            self._configured, key=lambda mid:self._due.get(mid,now))
        tickets = {}
        for mid in ids:
            if mid in self._inflight:
                tickets[mid] = self._inflight[mid]
                continue
            if not force and self._due.get(mid,now)>now:
                continue
            if len(self._inflight)>=self._max_workers:
                continue  # no unbounded executor queue; next scheduler tick retries due nodes
            profile,_,generation = self._configured[mid]
            self._sequence += 1
            ticket = (generation,self._sequence)
            self._inflight[mid] = ticket
            if self._pool is None:
                self._pool = ThreadPoolExecutor(max_workers=self._max_workers,thread_name_prefix="bridge-snapshot")
            try:
                self._pool.submit(self._query,mid,profile,ticket)
            except RuntimeError:
                self._inflight.pop(mid,None)
                self.manager_state[mid] = "offline"
                self._drop_rows_locked(mid)
                self._observed.pop(mid,None)
                continue
            tickets[mid] = ticket
        return tickets

    def _wait_locked(self, tickets, budget):
        # HTTP waiter deadline uses real monotonic time even with an injected
        # sample clock in deterministic tests.
        deadline = time.monotonic()+budget
        while any(self._inflight.get(mid)==ticket for mid,ticket in tickets.items()):
            remaining = deadline-time.monotonic()
            if remaining<=0 or self._closed:
                break
            self._changed.wait(remaining)

    def _poll_loop(self):
        next_scan = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if now >= next_scan:
                self._sync_profiles()
                next_scan = now + 1.0
            with self._changed:
                self._schedule_locked()
            self._stop.wait(0.1)

    def start_polling(self):
        with self._changed:
            if self._closed or self._poll_thread is not None:
                return
            self._poll_thread = threading.Thread(target=self._poll_loop,
                name="bridge-poll",daemon=True)
            self._poll_thread.start()

    def close(self):
        # Retire this launch; already-running read-only workers may finish,
        # but cannot publish. Do not block listener shutdown on network I/O.
        with self._changed:
            self._closed = True
            self._stop.set()
            pool = self._pool
            self.targets.clear()
            self.routes.clear()
            self._changed.notify_all()
        # Drain only local profile/grant reads that began before retirement.
        # Do not hold catalog_lock here: _sync_profiles takes profile_lock
        # before catalog_lock. Never join network workers or the poll thread.
        with self._profile_lock:
            pass
        if pool is not None:
            # Let any not-yet-started bounded worker run its closed check
            # and remove its ticket; cancelling a queued future would leak
            # that ticket and prevent a later explicit enable.
            pool.shutdown(wait=False,cancel_futures=False)

    def health(self):
        with self.catalog_lock:
            self._catalog_view()
            ready = (not self._closed and self._config_ok and bool(self._configured)
                     and all(self._fresh_locked(mid) for mid in self._configured))
            return {"bridge_id":self.bridge_id,"protocol_version":VERSION,
                    "status":"READY" if ready else "DEGRADED",
                    "catalog_revision":self.revision,"permissions":list(self.permissions),
                    "capabilities":dict(UNSUPPORTED)}

    def refresh(self, selected=None):
        self._sync_profiles()
        with self._changed:
            # Direct/manual instances support an explicit refresh. The
            # production polling lifecycle shares due work and its backoff;
            # repeated GETs do not override the schedule.
            manual = self._poll_thread is None
            tickets = self._schedule_locked(selected,force=manual)
            if manual:
                self._wait_locked(tickets,self._catalog_budget)
            else:
                # A cold start may have staggered not-yet-due nodes. Give
                # fast nodes a chance to publish within ONE reader budget.
                # Never wait past the budget or force offline/backoff polls.
                deadline = time.monotonic()+self._catalog_budget
                while not self._closed:
                    pending = any(self.manager_state.get(mid)=="pending"
                                  for mid in self._configured
                                  if selected is None or mid==selected)
                    working = any(self._inflight.get(mid)==ticket
                                  for mid,ticket in tickets.items())
                    remaining = deadline-time.monotonic()
                    if remaining<=0 or not (pending or working):
                        break
                    self._changed.wait(min(remaining,0.05))
                    tickets.update(self._schedule_locked(selected))
            targets = self._catalog_view()
            return {"bridge_id":self.bridge_id,"protocol_version":VERSION,
                    "catalog_revision":self.revision,"targets":targets}

    def _resolve(self, req):
        rid,tid=req["request_id"],req["target_id"]
        self._sync_profiles()
        with self._changed:
            old = self.targets.get(tid)
            if old is None:
                code,status = ("manager_unavailable",503) if any(
                    tid in ids for ids in self._known_targets.values()) else ("unknown_target",404)
                raise BridgeError(code,status,request_id=rid)
            mid = old["manager_id"]
            # Exact selected Manager only; never wait for the full catalog.
            tickets = self._schedule_locked(mid,force=True)
            self._wait_locked(tickets,self._admission_budget)
            ticket = tickets.get(mid)
            if (self._closed or ticket is None or self._completed.get(mid)!=ticket
                    or self.manager_state.get(mid)!="online" or not self._fresh_locked(mid)):
                raise BridgeError("manager_unavailable",503,request_id=rid)
            t=next((row for row in self._catalog_view() if row["target_id"]==tid), None)
            if t is None:
                raise BridgeError("unknown_target",404,request_id=rid)
            profile=self.routes.get(tid);revision=self.revision
        if t["instance_id"]!=req["instance_id"]:
            raise BridgeError("stale_instance",409,request_id=rid)
        if t["status"]=="BUSY":
            raise BridgeError("slot_busy",409,request_id=rid)
        if t["status"]!="READY" or "chat" not in t["allowed_operations"] or profile is None:
            raise BridgeError("target_not_ready",409,request_id=rid)
        return t,profile,revision

    @staticmethod
    def _admit(req,t):
        rid=req["request_id"];opts=req.get("options",{});caps=t["capabilities"];lim=t["limits"]
        for key in ("thinking","reasoning_effort","max_output_tokens"):
            if key in opts and opts[key]!="auto" and caps[key]!="supported":
                raise BridgeError("unsupported_capability",422,request_id=rid)
        if any(m.get("reasoning_content") for m in req["messages"]) and caps["assistant_reasoning_input"]!="supported":
            raise BridgeError("unsupported_capability",422,request_id=rid)
        if "max_output_tokens" in opts and lim["max_output_tokens"] is not None and opts["max_output_tokens"]>lim["max_output_tokens"]:
            raise BridgeError("output_limit",422,request_id=rid)
        messages=req["messages"]
        size=len(json.dumps({"slot_id":t["slot_id"],"model_id":t["model_id"],"instance_id":t["instance_id"],
                        "request_id":"0"*32,"messages":messages,**({"options":opts} if "options" in req else {})},ensure_ascii=False).encode("utf-8"))
        def over(key,value):
            return lim[key] is not None and value>lim[key]
        if (over("request_bytes",size) or over("history_messages",len(messages))
                or over("history_chars",sum(len(m["content"])+len(m.get("reasoning_content","")) for m in messages))
                or any(over("message_chars",len(m["content"])) or over("response_chars",len(m.get("reasoning_content",""))) for m in messages)):
            raise BridgeError("request_too_large",413,request_id=rid)

    def start(self, value):
        started=time.perf_counter()
        req=validate_request(value);rid=req["request_id"]
        self.journal.check_duplicate(self.principal,req)
        t,profile,rev=self._resolve(req)
        self._admit(req,t)
        if not self._current_read_grant() or "chat" not in self.permissions:
            raise BridgeError("forbidden",403,request_id=rid)
        with self.lock:
            self.journal.check_duplicate(self.principal,req)
            if any((a["target"]["manager_id"],a["target"]["slot_id"])==(t["manager_id"],t["slot_id"]) for a in self.active.values()):
                raise BridgeError("slot_busy",409,request_id=rid)
            mid=self.journal.claim(self.principal,req)
            active={"target":t,"profile":profile,"manager_rid":mid,"sequence":None,"dispatched":False}
            self.active[rid]=active
        return self._events(req,active,rev,started)

    def status(self,rid):
        if type(rid) is not str or not RID.fullmatch(rid):
            raise BridgeError("invalid_request",400)
        with self.lock:
            row=self.journal.get(self.principal,rid)
            result=Journal.public(row)
            a=self.active.get(rid)
            if a is not None and a["sequence"] is not None and row["state"] in ACTIVE:
                result["last_sequence"]=a["sequence"]
            return result

    def _forward_cancel(self,a):
        try:
            return self._cancel(a["profile"],a["target"]["slot_id"],a["manager_rid"]) is True
        except (ChatClientError,OSError,ValueError):
            return False

    def cancel(self,value):
        req=validate_request(value,cancel=True);rid=req["request_id"]
        with self.lock:
            row=self.journal.get(self.principal,rid)
            if (row["target_id"],row["instance_id"])!=(req["target_id"],req["instance_id"]):
                raise BridgeError("stale_instance",409,request_id=rid)
            row=self.journal.mark_cancel(self.principal,rid)
            a=self.active.get(rid)
            dispatch=a is not None and a["dispatched"] and row["state"]=="CANCEL_REQUESTED"
            if a is not None and not a["dispatched"] and row["state"]=="CANCEL_REQUESTED":
                row=self.journal.change(self.principal,rid,"CANCELLED",result_usage=usage())
        if dispatch:
            self._forward_cancel(a)
        with self.lock:
            row=self.journal.get(self.principal,rid)
            return {**{k:row[k] for k in ("request_id","target_id","instance_id","state")},
                    "cancel_accepted":bool(row["cancel_intent"]),"stop_confirmed":row["state"]=="CANCELLED"}

    def _events(self, req, a, revision, start):
        rid=req["request_id"];t=a["target"];up=None;seq=-1;seen_meta=False
        first_ms=None;manager_first_ms=None;engine_first_ms=None;observed_terminal=None
        def packet(kind,**fields):
            nonlocal seq
            seq+=1
            with self.lock:
                a["sequence"]=seq
            return {"type":kind,"request_id":rid,"sequence":seq,**fields}
        def meta(source=None):
            source=source or {}
            return packet("meta",**{k:t[k] for k in ("bridge_id","target_id","instance_id","manager_id","slot_id","model_id","capabilities","launch_configuration")},
                          protocol_version=VERSION,catalog_revision=revision,
                          execution_mode=source.get("execution_mode").upper() if source.get("execution_mode") in ("cpu","cuda","CPU","CUDA") else t["execution_mode"],
                          limits=_limits(source.get("transport_policy"),source.get("engine_limits"),context=t["limits"]["context_tokens"]) if source else t["limits"])
        def persist_terminal(state,finish_reason=None,out_usage=None,error=None,sequence=None,telemetry=None):
            out_usage=out_usage or usage()
            with self.lock:
                row=self.journal.change(self.principal,rid,state,error=error,result_usage=out_usage,
                    finish=finish_reason,sequence=sequence,telemetry=telemetry)
                # A proven pre-dispatch cancel may have committed already.
                if row["state"] != state:
                    raise BridgeError("internal_error",500,request_id=rid)
                if sequence is not None and (row["last_sequence"] is None or row["last_sequence"]<sequence):
                    self.journal.sequence(self.principal,rid,sequence)
        def finish(state,finish_reason=None,out_usage=None,error=None):
            out_usage=out_usage or usage()
            persist_terminal(state,finish_reason,out_usage,error,seq+1)
            return packet("done",state=state,finish_reason=finish_reason,usage=out_usage,error=error)
        try:
            with self.lock:
                row=self.journal.get(self.principal,rid)
                before=row["state"]=="CANCELLED" or row["state"]=="CANCEL_REQUESTED"
                if not before:
                    self.journal.change(self.principal,rid,"RUNNING")
                    a["dispatched"]=True
            if before:
                seen_meta=True
                yield meta()
                yield finish("CANCELLED")
                return
            up=self._stream(a["profile"],t["slot_id"],t["model_id"],req["messages"],
                         request_id=a["manager_rid"],instance_id=t["instance_id"],
                         options=req.get("options"))
            try:
                source=next(up)
            except StopIteration:
                raise ChatClientError("stream_truncated",502) from None
            if (source.get("type")!="meta" or any(source.get(k)!=t[k] for k in ("manager_id","slot_id","model_id","instance_id"))):
                raise ChatClientError("stream_identity_mismatch",502)
            seen_meta=True
            yield meta(source)
            with self.lock:
                state=self.journal.get(self.principal,rid)["state"]
            if state=="CANCEL_REQUESTED":
                self._forward_cancel(a)  # initial cancel may precede upstream registration
            yield packet("status",state=state)
            for event in up:
                typ=event.get("type")
                if typ in ("delta","reasoning"):
                    value=event.get("text")
                    if type(value) is not str or not value:
                        raise ChatClientError("invalid_stream_event",502)
                    if first_ms is None:
                        first_ms=(time.perf_counter()-start)*1000
                        timing=event.get("timing") or {}
                        engine_first_ms=_ms(timing.get("first_fragment_ms"))
                        rcv=_ms(timing.get("manager_received_unix_ms"));fwd=_ms(timing.get("manager_first_forward_unix_ms"))
                        if rcv is not None and fwd is not None:
                            manager_first_ms=_ms(fwd-rcv)  # same Manager clock, never cross-host subtraction
                    yield packet(typ,text=value)
                elif typ=="done":
                    u=usage(event.get("usage"))
                    reason=event.get("finish_reason")
                    reason=reason[:64] if isinstance(reason,str) and reason else None
                    # Manager DONE is authoritative even if the WUA socket
                    # disconnects while we emit the remaining packets.
                    timing=event.get("timing") or {}
                    telemetry={
                        "engine_ttft_ms":_ms(timing.get("first_fragment_ms")) if timing.get("first_fragment_ms") is not None else engine_first_ms,
                        "manager_ttft_ms":manager_first_ms,"bridge_ttft_ms":_ms(first_ms),
                        "engine_elapsed_ms":_ms(timing.get("total_ms")),
                        "bridge_elapsed_ms":(time.perf_counter()-start)*1000,
                        "engine_decode_tokens_per_second":None}
                    persist_terminal("SUCCEEDED",reason,u,sequence=seq,telemetry=telemetry)
                    observed_terminal="SUCCEEDED"
                    yield packet("usage",usage=u)
                    yield packet("telemetry",telemetry=telemetry)
                    yield finish("SUCCEEDED",reason,u)
                    return
                else:
                    raise ChatClientError("invalid_stream_event",502)
            raise ChatClientError("stream_truncated",502)
        except (ChatClientError,StopIteration) as exc:
            err,state=_error_from_manager(exc,rid,seen_meta=seen_meta)
            if not seen_meta:
                persist_terminal(state,error=err.data)
                observed_terminal=state
                raise err from None
            persist_terminal(state,error=err.data,sequence=seq)
            observed_terminal=state
            yield packet("error",error=err.data)
            yield finish(state,error=err.data)
        except GeneratorExit:
            raise
        finally:
            if up is not None:
                try:
                    up.close()
                except (OSError,ValueError):
                    pass
            with self.lock:
                row=self.journal.get(self.principal,rid)
                uncertain=row["state"] in ACTIVE
            if (uncertain or observed_terminal=="UNKNOWN") and a["dispatched"]:
                self._forward_cancel(a)
            if uncertain:
                with self.lock:
                    self.journal.change(self.principal,rid,"UNKNOWN",
                        error=BridgeError("upstream_failed",503,request_id=rid).data,
                        result_usage=usage(),sequence=seq if seq>=0 else None)
            with self.lock:
                if seq>=0:
                    self.journal.sequence(self.principal,rid,seq)
                self.active.pop(rid,None)


def dispatch(handler,bridge,port):
    """Handle only /bridge/v1 routes, not GUI session/CSRF or history."""
    path=handler.path
    def reject(err):
        if handler.command=="POST":
            return handler._reject_post(err.status,err.data)
        return handler._send_json(err.status,err.data)
    if (handler.headers.get("Host")!="127.0.0.1:"+str(port) or handler.client_address[0]!="127.0.0.1"):
        return reject(BridgeError("forbidden",403))
    if bridge is None:
        return reject(BridgeError("manager_unavailable",503))
    try:
        if handler.command=="GET":
            permission="read" if path in ("/bridge/v1/health","/bridge/v1/models") else "chat"
            bridge.authorize(handler.headers,permission)
            if path=="/bridge/v1/health":
                return handler._send_json(200,bridge.health())
            if path=="/bridge/v1/models":
                return handler._send_json(200,bridge.refresh())
            prefix="/bridge/v1/requests/"
            if path.startswith(prefix):
                return handler._send_json(200,bridge.status(path[len(prefix):]))
            raise BridgeError("unknown_request",404)
        bridge.authorize(handler.headers,"chat")
        if path not in ("/bridge/v1/chat/stream","/bridge/v1/chat/cancel"):
            raise BridgeError("unknown_request",404)
        lengths=handler.headers.get_all("Content-Length",[])
        if (handler.headers.get("Transfer-Encoding") or len(lengths)!=1
                or not re.fullmatch(r"[0-9]{1,10}",lengths[0])
                or handler.headers.get("Content-Type","").split(";")[0].strip()!="application/json"):
            raise BridgeError("invalid_request",400)
        n=int(lengths[0])
        if not 0<n<=MAX_BRIDGE_BODY:
            raise BridgeError("request_too_large",413)
        previous=handler.connection.gettimeout()
        try:
            handler.connection.settimeout(10)
            raw=handler.rfile.read(n)
        finally:
            handler.connection.settimeout(previous)
        if len(raw)!=n:
            raise BridgeError("invalid_request",400)
        try:
            value=json.loads(raw.decode("utf-8"),object_pairs_hook=no_duplicates,
                             parse_constant=lambda v: (_ for _ in ()).throw(ValueError("invalid constant")))
        except (ValueError,UnicodeError,RecursionError):
            raise BridgeError("invalid_request",400) from None
        if path=="/bridge/v1/chat/cancel":
            return handler._send_json(200,bridge.cancel(value))
        events=bridge.start(value)
        try:
            first=next(events)
            import socket
            handler.close_connection=True
            def emit(event):
                data=canonical(event)
                handler.wfile.write(("event: "+event["type"]+"\nid: "+str(event["sequence"])+"\ndata: ").encode("ascii")+data+b"\n\n")
                handler.wfile.flush()
            try:
                handler.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                handler._headers(200,"text/event-stream; charset=utf-8",None)
                emit(first)
                for event in events:
                    emit(event)
            except (OSError,TimeoutError,sqlite3.Error,BridgeError,ValueError):
                # Once 200 sent, only valid SSE or EOF; never append HTTP JSON.
                pass
        finally:
            events.close()
    except BridgeError as err:
        return reject(err)
    except (sqlite3.Error,OSError,ValueError,PermissionError):
        return reject(BridgeError("internal_error",503))


# Local owner UI lifecycle. The v1 routes, identity and journal are unchanged.
# This is not another listener, browser bearer transport, or restart mechanism.
OPT_IN_NAME = "studio-bridge-opt-in.json"


def _studio_private(folder, files=()):
    """Explicit-operation check, aligned with Studio's discovery security boundary."""
    import ctypes
    folder = Path(folder).absolute()
    if folder.resolve(strict=True) != folder or not folder.is_dir():
        raise PermissionError("unsafe_profile_path")
    for part in (folder, *folder.parents):
        st = part.lstat()
        if part.is_symlink() or getattr(st, "st_file_attributes", 0) & 0x400:
            raise PermissionError("unsafe_profile_reparse")
    paths = [folder]
    for path in files:
        p = Path(path)
        st = p.lstat()
        if (p.parent != folder or p.resolve(strict=True) != p or p.is_symlink()
                or getattr(st, "st_file_attributes", 0) & 0x400
                or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1 or st.st_size > 4096):
            raise PermissionError("unsafe_private_file")
        paths.append(p)
    if os.name != "nt":
        if any(p.stat().st_uid != os.getuid() or p.stat().st_mode & 0o077 for p in paths):
            raise PermissionError("unsafe_profile_acl")
        return
    get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
    get_drive_type.argtypes = [ctypes.c_wchar_p]
    get_drive_type.restype = ctypes.c_uint
    if get_drive_type(folder.anchor) != 3:
        raise PermissionError("unsafe_profile_drive")
    # One bounded, hidden ACL metadata operation on explicit enable/check/restore;
    # no polling, no repair or changes to the ACL, no secret contents.
    from pairing_client import _run_windows_powershell
    literals = ",".join("'" + str(p).replace("'", "''") + "'" for p in paths)
    script = (
        "$ErrorActionPreference='Stop';"
        "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;"
        "$trusted=@($sid,'S-1-5-18','S-1-5-32-544','S-1-3-4','S-1-3-0');"
        "foreach($p in @(" + literals + ")){"
        "$a=Get-Acl -LiteralPath $p;"
        "$d=[Security.AccessControl.RawSecurityDescriptor]::new($a.GetSecurityDescriptorBinaryForm(),0);"
        "if($d.Owner.Value -ne $sid){exit 7};"
        "if($null -eq $d.DiscretionaryAcl -or $d.DiscretionaryAcl.Count -gt 128){exit 11};"
        "foreach($ace in $d.DiscretionaryAcl){"
        "if($ace.AceType -notin @('AccessAllowed','AccessDenied')){exit 8};"
        "if($ace.AceType -eq 'AccessAllowed' -and $ace.SecurityIdentifier.Value -notin $trusted){exit 9}"
        "}};exit 0"
    )
    result = _run_windows_powershell(["-Command", script], timeout=12)
    if result.returncode:
        code = {7:"unsafe_profile_owner", 8:"unsafe_profile_ace",
                9:"unsafe_profile_acl", 11:"unsafe_profile_dacl"}.get(result.returncode, "acl_probe_failed")
        raise PermissionError(code)


# Public diagnostic codes are deliberately allowlisted. Do not serialize
# exception text, path, raw ACL, token, or a subprocess response.
_STUDIO_PRIVATE_CODES = frozenset({
    "unsafe_profile_path", "unsafe_profile_reparse", "unsafe_private_file",
    "unsafe_profile_acl", "unsafe_profile_drive", "unsafe_profile_owner",
    "unsafe_profile_ace", "unsafe_profile_dacl", "acl_probe_failed", "new_file_owner_failed",
    "identity_mismatch", "bridge_check_failed", "invalid_opt_in",
    "invalid_bridge_identity", "discovery_invalid", "discovery_identity_mismatch",
    "discovery_live_or_unknown", "discovery_changed", "recovery_guard_unavailable",
    "read_permission_revoked", "credential_unavailable"
})


def _studio_diagnostic(stage, exc):
    code = exc.args[0] if exc.args and isinstance(exc.args[0], str) else None
    if code not in _STUDIO_PRIVATE_CODES:
        code = ("permission_denied" if isinstance(exc, PermissionError) else
                "storage_error" if isinstance(exc, (OSError, sqlite3.Error)) else
                "invalid_data" if isinstance(exc, (ValueError, TypeError, KeyError)) else
                "operation_failed")
    return stage + ":" + code


def _windows_listener_pids(port):
    """Bounded native IPv4/IPv6 listener inventory, including wildcard binds.

    Unknown inventory is a conflict, not proof of staleness. No subprocess,
    polling, process termination, network credentials, or persistent changes.
    """
    if os.name != "nt":
        return None
    import ctypes as c
    from ctypes import wintypes as w
    query = c.WinDLL("iphlpapi", use_last_error=True).GetExtendedTcpTable
    query.argtypes = [c.c_void_p, c.POINTER(w.DWORD), w.BOOL, w.ULONG, c.c_int, w.ULONG]
    query.restype = w.DWORD
    pids = set()
    for family, words, port_index, pid_index in ((2, 6, 2, 5), (23, 14, 5, 13)):
        for _ in range(3):
            size = w.DWORD()
            if query(None, c.byref(size), False, family, 3, 0) != 122 or not 4 <= size.value <= 16 * 1024 * 1024:
                raise PermissionError("discovery_live_or_unknown")
            buf = c.create_string_buffer(size.value)
            result = query(buf, c.byref(size), False, family, 3, 0)
            if result == 122:
                continue
            if result:
                raise PermissionError("discovery_live_or_unknown")
            count = c.cast(buf, c.POINTER(w.DWORD))[0]
            stride = words * 4
            if 4 + count * stride > min(size.value, c.sizeof(buf)):
                raise PermissionError("discovery_live_or_unknown")
            for i in range(count):
                row = (w.DWORD * words).from_buffer(buf, 4 + i * stride)
                if socket.ntohs(row[port_index] & 0xffff) == port:
                    pids.add(int(row[pid_index]))
            break
        else:
            raise PermissionError("discovery_live_or_unknown")
    return pids


class StudioBridgeControl:
    """Own the existing Bridge inside the existing Web Client process."""

    def __init__(self, folder, port_getter, *, factory=None, security=_studio_private, recovery_guard=False):
        self.folder = Path(folder).absolute()
        self.port_getter = port_getter
        self.factory = factory or (lambda p: ClientBridge(p, initial_permissions=("read",), current_owner=True))
        self.security = security
        # Production sets this only while holding the cross-session profile
        # mutex and an exclusive loopback listener. Unit fixtures opt in explicitly.
        self.recovery_guard = recovery_guard
        self.lock = threading.RLock()
        self.bridge = None
        self.retired = None
        self.inflight = 0
        self.checking = False
        self.state = "disabled"
        self.error = None
        self.diagnostic = None
        self.checked_at = None
        self.checked_monotonic = None
        self.setting = self.folder / OPT_IN_NAME

    def _existing(self, *names):
        return [self.folder / name for name in names
                if os.path.lexists(self.folder / name)]

    def _read_setting(self):
        if not os.path.lexists(self.setting):
            return None
        self.security(self.folder, [self.setting])
        data = json.loads(_private_read(self.setting), object_pairs_hook=no_duplicates)
        if type(data) is not dict or set(data) != {"enabled"} or type(data["enabled"]) is not bool:
            raise ValueError("invalid_opt_in")
        return data["enabled"]

    def _persist(self, enabled):
        self.security(self.folder, self._existing(OPT_IN_NAME))
        _private_replace(self.setting, canonical({"enabled": enabled}), current_owner=True)
        self.security(self.folder, [self.setting])

    def _metadata(self, b):
        files = [self.folder / name for name in (IDENTITY_NAME, TOKEN_NAME, DISCOVERY_NAME)]
        files += self._existing(OPT_IN_NAME)
        self.security(self.folder, files)
        identity = json.loads(_private_read(files[0]), object_pairs_hook=no_duplicates)
        discovery = json.loads(_private_read(files[2]), object_pairs_hook=no_duplicates)
        if identity != {"bridge_id": b.bridge_id, "principal_id": b.principal,
                        "permissions": list(b.permissions)} or "read" not in b.permissions:
            raise ValueError("identity_mismatch")
        expected = {"bridge_id": b.bridge_id, "protocol_version": VERSION,
                    "origin": "http://127.0.0.1:" + str(self.port_getter()),
                    "credential_ref": TOKEN_NAME, "launch_identity": b.launch_id}
        if discovery != expected:
            raise ValueError("identity_mismatch")
        credential = b._token()
        self.security(self.folder, files)
        return credential

    def _failure(self, code, stage=None, exc=None):
        self.state, self.error, self.checked_at = "error", code, None
        self.diagnostic = _studio_diagnostic(stage, exc) if stage is not None else None

    def _stale_descriptor(self, path):
        # Never repair malformed, foreign or untrusted descriptors. The old
        # address is used only for a TCP liveness probe, never for credentials.
        files = self._existing(OPT_IN_NAME, IDENTITY_NAME, TOKEN_NAME, DISCOVERY_NAME)
        self.security(self.folder, files)
        if not all(os.path.lexists(self.folder / name) for name in (IDENTITY_NAME, TOKEN_NAME)):
            raise PermissionError("credential_unavailable")
        identity = _read_identity(self.folder / IDENTITY_NAME)
        if "read" not in identity["permissions"]:
            raise PermissionError("read_permission_revoked")
        raw = _private_read(path)
        try:
            d = json.loads(raw, object_pairs_hook=no_duplicates)
        except (ValueError, UnicodeError):
            raise ValueError("discovery_invalid") from None
        if (type(d) is not dict or set(d) != {"bridge_id", "protocol_version", "origin",
                                             "credential_ref", "launch_identity"}
                or d["protocol_version"] != VERSION or d["credential_ref"] != TOKEN_NAME
                or not all(type(d[k]) is str and RID.fullmatch(d[k]) for k in ("bridge_id", "launch_identity"))
                or type(d["origin"]) is not str):
            raise ValueError("discovery_invalid")
        if d["bridge_id"] != identity["bridge_id"]:
            raise ValueError("discovery_identity_mismatch")
        match = re.fullmatch(r"http://127\.0\.0\.1:([1-9][0-9]{3,4})", d["origin"])
        if not match or not 1024 <= int(match[1]) <= 65535:
            raise ValueError("discovery_invalid")
        token = _private_read(self.folder / TOKEN_NAME).decode("ascii").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", token):
            raise PermissionError("credential_unavailable")
        if not self.recovery_guard:
            raise PermissionError("recovery_guard_unavailable")
        port = int(match[1])
        listeners = _windows_listener_pids(port)
        if port == self.port_getter():
            # Our exclusive listener already owns the port, and the
            # cross-session profile mutex is held. No self-probe at startup.
            if listeners is not None and listeners != {os.getpid()}:
                raise PermissionError("discovery_live_or_unknown")
        else:
            if listeners:
                raise PermissionError("discovery_live_or_unknown")
            if listeners is None:
                # Portable unit fixtures only; production Windows recovery
                # requires native inventory and the profile exclusion guard.
                if os.name == "nt":
                    raise PermissionError("discovery_live_or_unknown")
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                    probe.settimeout(1)
                    if probe.connect_ex(("127.0.0.1", port)) != errno.ECONNREFUSED:
                        raise PermissionError("discovery_live_or_unknown")
            else:
                # The OS LISTEN table is authoritative for all local IPv4/
                # IPv6 listeners. Do not connect to an abandoned port:
                # Winsock refusal can exceed a short application timeout.
                # Unknown native results raise, and any new listener blocks.
                # _activate repeats the complete check before publication.
                if _windows_listener_pids(port) != set():
                    raise PermissionError("discovery_live_or_unknown")
        return raw, identity, token

    def _activate(self, *, persist):
        if self.bridge is not None:
            return
        if self.retired is not None:
            with self.retired.catalog_lock:
                if self.retired._inflight:
                    raise ChatClientError("bridge_busy",409)
            self.retired = None
        candidate = None
        stage = "preflight"
        try:
            self.security(self.folder, self._existing(OPT_IN_NAME, IDENTITY_NAME, TOKEN_NAME, DISCOVERY_NAME))
            identity_path = self.folder / IDENTITY_NAME
            if os.path.lexists(identity_path) and "read" not in _read_identity(identity_path)["permissions"]:
                raise PermissionError("read_permission_revoked")
            discovery = self.folder / DISCOVERY_NAME
            stale = None
            if os.path.lexists(discovery):
                stage = "recovery"
                stale = self._stale_descriptor(discovery)
            stage = "create_identity"
            candidate = self.factory(self.folder)
            stage = "publish"
            # Revalidate immediately before atomic publication. The profile
            # mutex serializes all supported producers, including across sessions.
            if stale is not None:
                stage = "recovery"
                if self._stale_descriptor(discovery) != stale:
                    raise PermissionError("discovery_changed")
                if (candidate.bridge_id != stale[1]["bridge_id"]
                        or candidate.principal != stale[1]["principal_id"]
                        or list(candidate.permissions) != stale[1]["permissions"]
                        or candidate._token() != stale[2]):
                    raise PermissionError("discovery_changed")
                stage = "publish"
            elif os.path.lexists(discovery):
                raise PermissionError("discovery_changed")
            candidate.publish(self.port_getter())
            stage = "validate_metadata"
            self._metadata(candidate)
            if persist:
                stage = "persist"
                self._persist(True)
            self.bridge = candidate
            candidate.start_polling()
            self.state, self.error, self.checked_at, self.diagnostic = "unverified", None, None, None
        except Exception as exc:
            if candidate is not None:
                candidate.close()
                candidate.unpublish()
                if self.bridge is candidate:
                    self.bridge = None
            self._failure("discovery_conflict" if stage == "recovery" else "activation_failed", stage, exc)

    def restore(self, legacy_opt_in=False):
        with self.lock:
            try:
                enabled = self._read_setting()
                if enabled is True or (enabled is None and legacy_opt_in):
                    self._activate(persist=enabled is None)
            except Exception as exc:
                self._failure("opt_in_unavailable", "restore", exc)

    def _busy(self):
        if self.inflight or self.checking:
            return True
        if self.bridge is not None:
            with self.bridge.lock:
                return bool(self.bridge.active)
        return False

    def _disable(self):
        if self._busy():
            raise ChatClientError("bridge_busy", 409)
        # Revoke this process's route even if durable preference is unavailable.
        if self.bridge is not None:
            old = self.bridge
            self.bridge = None
            old.close()
            self.retired = old
            old.unpublish()
        self.state, self.error, self.checked_at, self.diagnostic = "disabled", None, None, None
        try:
            self._read_setting()
            self._persist(False)
        except Exception as exc:
            self._failure("disable_not_persisted", "disable", exc)
            return
        if os.path.lexists(self.folder / DISCOVERY_NAME):
            self._failure("discovery_conflict")

    def close(self):
        with self.lock:
            if self.bridge is not None:
                self.bridge.close()
                self.bridge.unpublish()
                self.bridge = None

    def route(self, handler):
        with self.lock:
            b = self.bridge
            if b is not None:
                self.inflight += 1
        try:
            return dispatch(handler, b, self.port_getter())
        finally:
            if b is not None:
                with self.lock:
                    self.inflight -= 1

    def public(self):
        with self.lock:
            b = self.bridge
            state = "checking" if self.checking else self.state
            if state in ("verified", "degraded") and (self.checked_monotonic is None or
                    time.monotonic() - self.checked_monotonic >= 60):
                state = "unverified"
            reveal = b is not None and state in ("unverified", "verified", "degraded")
            return {"enabled": b is not None, "state": state, "protocol_version": VERSION,
                    "profile_path": str(self.folder) if reveal else None,
                    "bridge_id": b.bridge_id if reveal else None,
                    "checked_at": self.checked_at, "error": self.error,
                    "diagnostic": self.diagnostic}

    def _get(self, path, credential, *, timeout=3.0):
        # Actual v1 HTTP GET against this exact listener, without proxies,
        # redirects, fallback, browser credentials, or model inference.
        import http.client
        conn = http.client.HTTPConnection("127.0.0.1", self.port_getter(), timeout=timeout)
        try:
            conn.request("GET", path, headers={"Authorization": "Bearer " + credential})
            response = conn.getresponse()
            raw = response.read(4 * 1024 * 1024 + 1)
            if response.status != 200 or len(raw) > 4 * 1024 * 1024:
                raise ValueError("bridge_check_failed")
            return json.loads(raw, object_pairs_hook=no_duplicates)
        finally:
            conn.close()

    def _check(self):
        with self.lock:
            if self.bridge is None:
                raise ChatClientError("bridge_disabled", 409)
            if self.checking:
                raise ChatClientError("bridge_busy", 409)
            self.checking = True
            b = self.bridge
        stage = "metadata"
        try:
            credential = self._metadata(b)
            deadline = time.monotonic()+3.0
            def remaining():
                budget = deadline-time.monotonic()
                if budget<=0:
                    raise TimeoutError("bridge_check_timeout")
                return budget
            for _ in range(3):
                stage = "catalog"
                catalog = self._get("/bridge/v1/models", credential,timeout=remaining())
                stage = "health"
                health = self._get("/bridge/v1/health", credential,timeout=remaining())
                if (type(catalog) is dict and type(health) is dict and
                        catalog.get("catalog_revision") == health.get("catalog_revision")):
                    break
            stage = "validate_result"
            if (type(catalog) is not dict or type(health) is not dict
                    or any(x.get("bridge_id") != b.bridge_id or x.get("protocol_version") != VERSION
                           for x in (catalog, health))
                    or health.get("permissions") != list(b.permissions)
                    or health.get("status") not in ("READY", "DEGRADED")
                    or type(catalog.get("targets")) is not list
                    or any(type(t) is not dict or t.get("bridge_id") != b.bridge_id for t in catalog["targets"])
                    or type(catalog.get("catalog_revision")) is not str
                    or health.get("catalog_revision") != catalog["catalog_revision"]
                    or self._metadata(b) != credential):
                raise ValueError("bridge_check_failed")
            from bridge_core import now
            with self.lock:
                self.state = "verified" if health["status"] == "READY" else "degraded"
                self.checked_at, self.error, self.diagnostic = now(), None, None
                self.checked_monotonic = time.monotonic()
        except Exception as exc:
            with self.lock:
                self._failure("verification_failed", stage, exc)
        finally:
            with self.lock:
                self.checking = False
        return self.public()

    def command(self, payload):
        action = payload.get("action") if type(payload) is dict else None
        if action in ("enable", "disable"):
            if set(payload) != {"action", "confirmed"} or payload["confirmed"] is not True:
                raise ChatClientError("confirmation_required", 400)
        elif action in ("status", "check"):
            if set(payload) != {"action"}:
                raise ChatClientError("invalid_bridge_action", 400)
        else:
            raise ChatClientError("invalid_bridge_action", 400)
        if action == "check":
            return self._check()
        with self.lock:
            if action == "enable":
                if self._busy():
                    raise ChatClientError("bridge_busy", 409)
                try:
                    self._read_setting()
                    self._activate(persist=True)
                except ChatClientError:
                    raise
                except Exception as exc:
                    self._failure("opt_in_unavailable", "read_opt_in", exc)
            elif action == "disable":
                self._disable()
            return self.public()
