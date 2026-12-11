"""CONTROL-01 admission/API coordinator. Process authority remains ColibriRunner.

No import-time writes or launches. Disabled unless server owner_go is explicitly
true. SQLite transactions serialize admission across Manager processes. Failed or
ambiguous instances remain quarantined until verified runner cleanup; recovery
never adopts or kills a process by name/PID alone.
"""
from contextlib import closing
from dataclasses import asdict, replace
import json
import math
from pathlib import Path
import re
import sqlite3
import threading
import time
import uuid

from resource_catalog import initial_catalogue
from resource_policy import assess
from cuda_profile import normalize, DEFAULT_PROFILE, resolve_placement
from slot_registry import SlotRegistry
from colibri2_runner import RunnerSpec, configured
import colibri2_runner as runner


class ControlError(RuntimeError):
    def __init__(self, reason, status=409):
        super().__init__(reason)
        self.reason, self.status = reason, status


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


class ColibriBackend:
    """Adapter to the existing supervisor, handles, jobs, stop events and watchdog."""
    def __init__(self, *, process_inventory_timeout_seconds=None):
        from windows_process import DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS, validate_process_inventory_timeout
        self.process_inventory_timeout_seconds = validate_process_inventory_timeout(
            DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS if process_inventory_timeout_seconds is None else process_inventory_timeout_seconds)

    def telemetry(self):
        # ModelControl checks configured host before invoking this adapter.
        from windows_process import NativeWindows
        native = NativeWindows()
        from resource_policy import read_vram
        gpu=read_vram()
        return {**native.memory(), "ports": [r["port"] for r in native.listeners()],
                "sampled": time.monotonic(), "verified": True,
                "vram_free_gib":gpu["free_gib"] if gpu else None,
                "vram_total_gib":gpu["total_gib"] if gpu else None,
                "gpu_devices":gpu.get("devices") if gpu else None}

    def preflight(self, spec):
        with configured(spec):
            from windows_process import NativeWindows
            plan = runner.make_plan(NativeWindows())
            runner.verify_review(plan)

    def status(self, spec, instance_id, *, recover=False):
        with configured(spec):
            state = runner.run("status")
        if state.get("session") != instance_id:
            return {"state": "ERROR", "reason": "instance_identity_unverified", "released": False}
        status = state.get("state")
        if status in ("STOPPED", "ERROR") and state.get("job_cleanup_confirmed") is True:
            if any(r["port"] == spec.port for r in runner.NativeWindows().listeners()):
                return {"state":"ERROR", "released":False, "reason":"recovery_port_occupied"}
            reason = "orphan_recovered" if state.get("reason") == "orphan_recovered" else "runner_finished"
            if status == "ERROR":
                # Never publish raw exceptions/paths/credentials. The isolated
                # state file retains the exact original diagnostic.
                detail = str(state.get("reason") or "")
                match = re.match(r"\[WinError (\d+)\]", detail)
                if match and match.group(1) in ("5", "32", "33") and "state.json" in detail:
                    reason = "state_file_winerror_" + match.group(1)
                elif match and len(match.group(1)) <= 5:
                    reason = "runner_winerror_" + match.group(1)
                elif detail == "Owned gateway exited; inspect the isolated stderr log":
                    reason = "gateway_exited"
                elif detail == "Colibri2 lost verified readiness; closing only owned job":
                    reason = "readiness_lost"
                elif detail == "CPU load timeout; closing only owned job":
                    reason = "load_timeout"
            return {"state": status, "released": True, "reason": reason}
        if state.get("supervisor_verified") and status in ("STARTING", "READY", "STOPPING", "PREPARING"):
            return {"state": "STARTING" if status == "PREPARING" else status,
                    "released": False, "reason": None}
        if recover and state.get("supervisor_verified") is False:
            try:
                with configured(spec):
                    if runner.recover_orphan(runner.NativeWindows(
                            process_inventory_timeout_seconds=self.process_inventory_timeout_seconds), instance_id):
                        return {"state":"STOPPED", "released":True, "reason":"orphan_recovered"}
            except Exception:
                return {"state":"ERROR", "released":False, "reason":"recovery_unverified"}
        return {"state": "ERROR", "released": False, "reason": "supervisor_unverified"}

    def recover_status(self, spec, instance_id):
        return self.status(spec, instance_id, recover=True)

    def start(self, spec, instance_id):
        with configured(spec):
            runner.run("start", acknowledge=True, session_id=instance_id, wait=1)

    def stop(self, spec, instance_id):
        with configured(spec):
            state = runner.read_state()
            if not state or state.get("session") != instance_id:
                raise ControlError("instance_identity_unverified")
            runner.run("stop")


class ModelControl:
    def __init__(self, config, *, backend=None, dispatch=None):
        self.config = config
        from windows_process import DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS
        self.backend = backend or ColibriBackend(process_inventory_timeout_seconds=config.get(
            "process_inventory_timeout_seconds", DEFAULT_PROCESS_INVENTORY_TIMEOUT_SECONDS))
        self.dispatch = dispatch or self._dispatch
        self.db_path = None
        self._memory_lock = threading.Lock()
        self._memory_samples = {}
        self._gpu_sample = None
        self.registry = SlotRegistry(config)
        options = config.get("control", {})
        if options.get("owner_go") is True:
            if backend is None:
                import socket
                if options.get("host", "").casefold() != socket.gethostname().casefold():
                    raise ValueError("Wrong control host")
            root = Path(options["state_dir"])
            if not root.is_absolute() or not root.is_dir() or root.is_symlink():
                raise ValueError("Existing private control state directory required")
            # Same private-ACL checker as the existing pairing configuration.
            from pairing_server import _require_private_acl
            _require_private_acl(root)
            path = root / "control.sqlite3"
            if path.is_symlink():
                raise ValueError("Invalid control journal")
            self.db_path = path
            with self.db() as db:
                db.execute("CREATE TABLE IF NOT EXISTS instances (id TEXT PRIMARY KEY, slot TEXT NOT NULL, model TEXT NOT NULL, mode TEXT NOT NULL, owner TEXT NOT NULL, state TEXT NOT NULL, released INTEGER NOT NULL, spec TEXT NOT NULL, reason TEXT, created REAL NOT NULL)")
                db.execute("CREATE UNIQUE INDEX IF NOT EXISTS reserved_slot ON instances(slot) WHERE released=0")
                db.execute("CREATE TABLE IF NOT EXISTS requests (owner TEXT, id TEXT, fingerprint TEXT NOT NULL, instance TEXT NOT NULL, PRIMARY KEY(owner,id))")
                self.registry.initialize(db)
                self._initialize_instance_events(db)
                from restart_runtime import initialize as initialize_restarts
                initialize_restarts(db)
                db.commit()

    @staticmethod
    def _initialize_instance_events(db):
        # Same transaction as lifecycle changes: no lost transition and no
        # duplicates from ordinary status polling. No prompt, owner or spec data.
        db.execute("""CREATE TABLE IF NOT EXISTS instance_events (
            event_id INTEGER PRIMARY KEY, utc TEXT NOT NULL,
            instance_id TEXT NOT NULL, slot TEXT NOT NULL, model TEXT NOT NULL,
            mode TEXT NOT NULL, previous_state TEXT, state TEXT NOT NULL,
            released INTEGER NOT NULL, reason TEXT)""")
        db.execute("CREATE INDEX IF NOT EXISTS instance_events_by_instance ON instance_events(instance_id,event_id)")
        db.execute("""CREATE TRIGGER IF NOT EXISTS instance_events_insert
            AFTER INSERT ON instances BEGIN
            INSERT INTO instance_events(utc,instance_id,slot,model,mode,previous_state,state,released,reason)
            VALUES(strftime('%Y-%m-%dT%H:%M:%fZ','now'),NEW.id,NEW.slot,NEW.model,NEW.mode,NULL,NEW.state,NEW.released,NEW.reason);
            END""")
        db.execute("""CREATE TRIGGER IF NOT EXISTS instance_events_update
            AFTER UPDATE OF state,released,reason ON instances
            WHEN OLD.state IS NOT NEW.state OR OLD.released IS NOT NEW.released OR OLD.reason IS NOT NEW.reason
            BEGIN
            INSERT INTO instance_events(utc,instance_id,slot,model,mode,previous_state,state,released,reason)
            VALUES(strftime('%Y-%m-%dT%H:%M:%fZ','now'),NEW.id,NEW.slot,NEW.model,NEW.mode,OLD.state,NEW.state,NEW.released,NEW.reason);
            END""")

    @staticmethod
    def _dispatch(fn):
        threading.Thread(target=fn, daemon=True).start()

    def db(self):
        return closing(sqlite3.connect(self.db_path, timeout=8))

    def _auth(self, principal):
        if not principal or principal.get("control_models") is not True:
            raise ControlError("control_models_required", 403)
        if self.db_path is None:
            raise ControlError("owner_go_required", 503)

    def restart_status(self, principal, request_id):
        from restart_runtime import status
        return status(self, principal, request_id)

    def _spec(self, slot, key, mode):
        options = self.config.get("control", {})
        review = options.get("reviews", {}).get(key, {}).get(mode, {})
        return RunnerSpec(slot["slot_id"], slot["api_port"], key, mode, review,
            host=options.get("host", runner.SERVER), project=str(Path(self.config["colibri_root"]).parent),
            colibri_root=self.config["colibri_root"], models_root=self.config["models_root"],
            instance_root=options.get("instance_root", str(Path(self.config["colibri_root"]) / "manager_dev")),
            manager_root=str(Path(__file__).resolve().parent),
            primary_port=next((s["api_port"] for s in self.config["slots"]
                               if s["slot_id"] == "slot1" or s.get("protected")), 8000),
            manager_port=self.config.get("listen_port",8443))

    def assert_chat_allowed(self, slot_id):
        if self.db_path:
            with self.db() as db:
                row = db.execute("SELECT state FROM instances WHERE slot=? AND released=0", (slot_id,)).fetchone()
            if row and row[0] != "READY":
                raise ControlError("instance_not_ready")

    def chat_binding(self, slot_id, *, with_mode=False):
        if self.db_path:
            with self.db() as db:
                row = db.execute("SELECT id,state,mode FROM instances WHERE slot=? AND released=0", (slot_id,)).fetchone()
            if row:
                if row[1] != "READY":
                    raise ControlError("instance_not_ready")
                return (row[0], row[2]) if with_mode else row[0]
        return (None, None) if with_mode else None

    def effective_principal(self, principal):
        if not self.db_path:return principal
        with self.db() as db:return self.registry.principal(db,principal)

    def runtime_config(self,current):
        if not self.db_path:return current
        with self.db() as db:
            slots=self.registry.definitions(db)
            clients=[self.registry.principal(db,p) for p in current["clients"]]
        return {**current,"slots":slots,"clients":clients}

    @staticmethod
    def gpu_restart_active(db):
        return db.execute("""SELECT 1 FROM restart_jobs WHERE mode='cuda'
            AND stage IN ('STOPPING','WAITING_RELEASE','CHECKING','STARTING') LIMIT 1""").fetchone() is not None

    def _gate(self,key,mode,telemetry,rows,context_tokens=None,cuda_profile=None,*,placement_check=False,
              pinned_gpu_ids=None,defer_gpu_reserve=False):
        review=self.config.get("control",{}).get("reviews",{}).get(key,{}).get(mode,{})
        if review.get("evidence") not in ("measured","bounded_owner_trial") or not review.get("source_hashes"):
            raise ControlError("runtime_review_required")
        reservations=[]
        for row in rows:
            if row["released"]:continue
            spec=json.loads(row["spec"])
            resources=spec.get("resources") or {
                "ram_gib":spec.get("review",{}).get("ram_gib"),
                "vram_gib":spec.get("review",{}).get("vram_gib") if row["mode"]=="cuda" else 0}
            reservations.append({**resources,"state":row["state"]})
        # A measurement for a different context is not an estimate for this launch.
        estimated=review
        if cuda_profile is not None or (context_tokens is not None and context_tokens != review.get("launch",{}).get("context_tokens")):
            estimated={**review,"ram_gib":None,"vram_gib":None}
        try:
            placement=None
            if mode=="cuda" and placement_check:
                active=[json.loads(r["spec"]).get("resources",{}).get("gpu_placement")
                        for r in rows if r["mode"]=="cuda" and not r["released"]]
                explicit=cuda_profile is not None and "gpu_mode" in cuda_profile
                if explicit:
                    placement=resolve_placement(cuda_profile,telemetry.get("gpu_devices"),
                        [i for group in active if group for i in group],
                        legacy_active=any(not group for group in active), pinned_ids=pinned_gpu_ids,
                        defer_reserve=defer_gpu_reserve)
                    telemetry={**telemetry,"vram_free_gib":placement["free_gib"],
                        "vram_total_gib":placement["total_gib"]}
                    # Exclusive managed groups do not share VRAM reservations.
                    reservations=[{**r,"vram_gib":0} for r in reservations]
                elif any(active):
                    raise ValueError("gpu_selection_required")
            result=assess(self.config,estimated,mode,telemetry,reservations)
            if placement is not None:
                result["policy"]["gpu_placement"]=placement["gpu_ids"]
                result["forecast"]["gpu_placement"]=placement
                if defer_gpu_reserve:
                    result["warnings"].append("gpu_restart_memory_recheck")
                    result["requires_ack"]=True
                if "gpu_weight_cap_gib" in placement:
                    result["policy"]["gpu_weight_cap_gib"]=placement["gpu_weight_cap_gib"]
                    result["warnings"].append("gpu_reserve_estimate_only")
                    result["requires_ack"]=True
                if placement["budget_exceeds_hint"] and "low_vram_forecast" not in result["warnings"]:
                    result["warnings"].append("low_vram_forecast")
            if context_tokens is not None:
                result["policy"]["context_tokens"]=context_tokens
                result["forecast"]["context_tokens"]=context_tokens
                if estimated is not review:
                    result["forecast"]["estimate_evidence"]="context_unmeasured"
            if cuda_profile is not None:
                result["policy"]["cuda_profile"]=cuda_profile
                result["forecast"]["estimate_evidence"]="cuda_profile_unmeasured"
                result["forecast"]["cuda_profile"]=cuda_profile
            return result
        except ValueError as error:
            reason=str(error)
            raise ControlError(reason,503 if reason.endswith("unknown") else 409) from None

    def _rows(self, db):
        return [dict(zip(("instance_id", "slot_id", "model_key", "mode", "owner", "state",
                          "released", "spec", "reason", "created"), row))
                for row in db.execute("SELECT * FROM instances")]

    def _vram_reserved(self, rows):
        reviews = self.config.get("control", {}).get("reviews", {})
        return sum(reviews.get(r["model_key"], {}).get("cuda", {}).get("vram_gib", 0)
                   for r in rows if r.get("mode") == "cuda" and not r.get("released", False))

    def _installed_model(self, key, profiles):
        """Read the trusted profile and model metadata; never infer installation from a folder."""
        profile = profiles.get(initial_catalogue()[key].profile)
        if (type(profile) is not dict or type(profile.get("folder")) is not str
                or not profile["folder"] or type(profile.get("subfolder", "")) is not str):
            return False, None
        try:
            root = Path(self.config["models_root"]).resolve()
            folder = (root / profile["folder"]).resolve()
            model = (folder / profile.get("subfolder", "")).resolve()
            if not folder.is_relative_to(root) or not model.is_relative_to(folder) or not model.is_dir():
                return False, profile["folder"]
            runner.validate_model(model, root, profile, model_key=key)
            return True, profile["folder"]
        except (OSError, ValueError, KeyError, TypeError, AttributeError, runner.StartDenied):
            return False, profile["folder"]

    def _sync(self, db):
        for row in self._rows(db):
            # A confirmed Restart owns this slot until its replacement is
            # reserved atomically. Do not release it through status polling.
            if db.execute("""SELECT 1 FROM restart_jobs
                  WHERE old_instance=? AND stage IN
                  ('STOPPING','WAITING_RELEASE','CHECKING','STARTING')""",
                  (row["instance_id"],)).fetchone() and not row["released"]:
                continue
            # Keep an accepted STOP exclusive during the runner's 60s wait,
            # including a margin for dispatch and final identity verification.
            grace = {"STARTING": 10, "STOPPING": 70}.get(row["state"], 0)
            if row["released"] or time.time() - row["created"] < grace:
                continue
            try:
                status = self.backend.status(RunnerSpec(**json.loads(row["spec"])), row["instance_id"])
            except Exception:
                status = {"state": "ERROR", "reason": "recovery_unverified", "released": False}
            db.execute("UPDATE instances SET state=?,reason=?,released=? WHERE id=?",
                (status["state"], status.get("reason"), int(status.get("released") is True), row["instance_id"]))

    def watchdog_once(self):
        """Reconcile even without clients; slow orphan checks outside DB lock."""
        if self.db_path is None:
            return
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._sync(db)
            pending = [r for r in self._rows(db) if not r["released"] and r["state"]=="ERROR"]
            db.commit()
        recover = getattr(self.backend, "recover_status", None)
        if recover is None:
            return
        for row in pending:
            try:
                status = recover(RunnerSpec(**json.loads(row["spec"])), row["instance_id"])
            except Exception:
                status = {"state":"ERROR", "reason":"recovery_unverified", "released":False}
            with self.db() as db:
                # A new READY/STOPPING state or an already released row wins.
                db.execute("UPDATE instances SET state=?,reason=?,released=? WHERE id=? AND state='ERROR' AND released=0",
                    (status["state"],status.get("reason"),int(status.get("released") is True),row["instance_id"]))
                db.commit()

    def sample_memory(self):
        """One bounded background pass. No model requests, DB write-lock or raw PID data in API."""
        if self.db_path is None or not isinstance(self.backend, ColibriBackend):
            return
        with self.db() as db:
            rows=[r for r in self._rows(db) if not r["released"]]
        native=runner.NativeWindows()
        sampled={}
        private={}
        for row in rows:
            identity=row["instance_id"]
            try:
                spec=RunnerSpec(**json.loads(row["spec"]))
                with configured(spec):
                    state=runner.read_state()
                if (not state or state.get("session") != identity or
                        native.record_state(state.get("supervisor")) != "alive"):
                    continue
                gateway=state.get("gateway")
                if not native.same(gateway,gateway):
                    continue
                name=rf"Global\UltraLLM-{spec.slot_id}-job-{identity}"
                if state.get("job_name",name)!=name:
                    continue
                measured=native.job_memory(name,gateway)
                records=measured.pop("records")
                sampled[identity]={**measured,"vram_gib":None,"sampled":time.monotonic()}
                if spec.backend=="cuda":
                    private[identity]=records
            except Exception:
                continue
        from resource_policy import read_vram, process_gpu_memory, process_vram
        device=read_vram()
        if private:
            windows_gpu=process_gpu_memory(per_device=True)
            gpu=process_vram()
            for identity,records in private.items():
                engines=[r for r in records if Path(r["exe"]).name.casefold()=="qwen36.exe"]
                matches=[gpu[r["pid"]] for r in records if r["pid"] in gpu]
                if (engines and all(r["pid"] in gpu for r in engines) and matches and
                        all(x is not None for x in matches) and
                        all(native.record_state(r)=="alive" for r in records)):
                    sampled[identity]["vram_gib"]=round(sum(matches),3)
                attributed=[windows_gpu[r["pid"]] for r in records if r["pid"] in windows_gpu]
                if (engines and all(r["pid"] in windows_gpu for r in engines) and
                        all(native.record_state(r)=="alive" for r in records)):
                    grouped = {}
                    for process in attributed:
                        for device,usage in process.get("devices",{}).items():
                            dest=grouped.setdefault(device,{})
                            for field,value in usage.items():
                                dest[field]=dest.get(field,0)+value if number(value) and dest.get(field,0) is not None else None
                    if grouped:
                        sampled[identity]["gpu_nodes"]=grouped
                    for key in ("dedicated_gib","shared_gib"):
                        if attributed and all(number(x.get(key)) for x in attributed):
                            sampled[identity]["vram_gib" if key=="dedicated_gib" else "vram_shared_gib"]=round(sum(x[key] for x in attributed),3)
        with self._memory_lock:
            self._memory_samples=sampled
            self._gpu_sample={**device,"sampled":time.monotonic()} if device and number(device.get("used_gib")) else None

    def _memory_for(self, identity):
        with self._memory_lock:
            row=self._memory_samples.get(identity)
            if not row or not 0<=time.monotonic()-row["sampled"]<=20:
                return None
            return {k:v for k,v in row.items() if k!="sampled"} | {
                "age_seconds":round(time.monotonic()-row["sampled"],1)}

    def _gpu_for(self):
        with self._memory_lock:
            row=self._gpu_sample
            if not row or not 0<=time.monotonic()-row["sampled"]<=20:
                return None
            return {k:v for k,v in row.items() if k!="sampled"} | {
                "age_seconds":round(time.monotonic()-row["sampled"],1)}

    def watchdog_loop(self, stop_event, interval=5):
        import logging
        log = logging.getLogger(__name__)
        while not stop_event.wait(interval):
            try:
                self.watchdog_once()
                self.sample_memory()
            except Exception:
                log.warning("Manager watchdog reconciliation unavailable")

    @staticmethod
    def _public(row, principal):
        spec=RunnerSpec(**json.loads(row["spec"]))
        return {k:row[k] for k in ("instance_id", "slot_id", "model_key", "mode", "state", "reason")} | {
            "model_id": spec.api_id,
            **({"cuda_profile":spec.review.get("launch",{}).get("cuda_profile"),
                **({"gpu_placement":spec.resources["gpu_placement"]} if spec.resources.get("gpu_placement") else {})}
               if row["mode"]=="cuda" else {}),
            "released": bool(row["released"]),
            "can_stop": row["owner"] == principal["client_id"] and not row["released"]
                        and row["state"] in ("STARTING", "READY") and principal.get("control_models") is True}

    def cuda_status(self, principal, slot_id, identity):
        principal=self.effective_principal(principal)
        if slot_id not in principal["allowed_slots"]:
            raise ControlError("slot_not_authorized",403)
        if self.db_path is None:
            raise ControlError("control_unavailable",503)
        with self.db() as db:
            row=next((r for r in self._rows(db) if r["slot_id"]==slot_id and
                      r["instance_id"]==identity and not r["released"] and r["mode"]=="cuda"),None)
        if row is None:
            raise ControlError("instance_identity_mismatch",409)
        return {"manager_id":self.config["manager_id"],"slot_id":slot_id,"instance_id":identity,
                "gpu":self._gpu_for(),"memory":self._memory_for(identity)}

    def catalog(self, principal):
        principal=self.effective_principal(principal)
        definitions=self.config["slots"]
        instances = []
        all_rows = []
        restarting_cuda = False
        if self.db_path:
            with self.db() as db:
                db.execute("BEGIN IMMEDIATE")
                self._sync(db)
                definitions=self.registry.definitions(db)
                for slot in definitions:
                    if slot["slot_id"] in principal["allowed_slots"] and not slot["protected"] and slot["model_key"]:
                        slot["cuda_profile"]=self.registry.cuda_profile(db,slot["slot_id"],slot["model_key"])
                all_rows = self._rows(db)
                restarting_cuda = self.gpu_restart_active(db)
                visible = [r for r in all_rows if not r["released"]]
                active_slots = {r["slot_id"] for r in visible}
                latest = {}
                for row in sorted(all_rows, key=lambda r:r["created"], reverse=True):
                    if row["released"] and row["slot_id"] not in active_slots:
                        latest.setdefault(row["slot_id"], row)
                instances = [self._public(r, principal) for r in [*visible, *latest.values()]
                             if r["slot_id"] in principal["allowed_slots"]]
                db.commit()
        for item in instances:
            if not item["released"]:
                item["memory"] = self._memory_for(item["instance_id"])
        models = []
        checks={}
        if self.db_path:
            with self.db() as db:
                checks={(r[0],r[1]):(r[2],r[3]) for r in db.execute("SELECT * FROM model_checks")}
        telemetry = None
        from server_preflight import read_profiles
        profiles = read_profiles(Path(self.config.get("colibri_root", ".")) / "ULTRA-CONTROL.py")
        for key, choice in initial_catalogue().items() if principal["allowed_slots"] else ():
            if principal.get("allowed_models") is not None and key not in principal["allowed_models"]:
                continue
            present, directory_name = self._installed_model(key, profiles)
            modes = {}
            for mode in ("cpu", "cuda"):
                try:
                    self._auth(principal)
                    if not present:
                        raise ControlError("model_files_unverified")
                    if telemetry is None:
                        telemetry = self.backend.telemetry()
                    t = telemetry
                    if mode=="cuda" and restarting_cuda:
                        raise ControlError("gpu_restart_in_progress")
                    assessment=self._gate(key, mode, t, all_rows)
                    if not any(not s.get("protected") and s["slot_id"] in principal["allowed_slots"]
                               and s["api_port"] != self.config.get("listen_port",8443)
                               and s["api_port"] not in t["ports"]
                               and not any(i["slot_id"] == s["slot_id"] and not i["released"] for i in all_rows)
                               for s in definitions):
                        raise ControlError("no_free_authorized_slot")
                    modes[mode] = {"available":True,"reason":None,**{k:assessment[k] for k in ("forecast","warnings","requires_ack","risk_ack_allowed")}}
                except ControlError as error:
                    modes[mode] = {"available": False, "reason": error.reason}
                except Exception:
                    modes[mode] = {"available": False, "reason": "runtime_or_telemetry_unverified"}
            profile = profiles.get(choice.profile, {})
            checked={mode:checks.get((key,mode)) for mode in ("cpu","cuda")}
            reviewed=self.config.get("control",{}).get("reviews",{}).get(key,{})
            compatible=present and any(value and value[0]==json.dumps(reviewed.get(mode,{}),sort_keys=True) for mode,value in checked.items())
            models.append({"key": key, "name": choice.display_name, "modes": modes,
                "files_present":present,"installation_checked":True,"runtime_checked":compatible,
                "running_instances":sum(r["model_key"]==key and r["state"]=="READY" and not r["released"] for r in all_rows),
                "directory_name": directory_name, "api_ids": [profile["model_id"]] if type(profile) is dict and profile.get("model_id") else []})
        # Global reservation hints intentionally expose no foreign slot or owner identity.
        # The launch transaction re-evaluates inventory and ownership, not this UI view.
        selection=None
        if self.db_path is not None and principal["allowed_slots"]:
            sample=self._gpu_for()
            devices=sample.get("devices") if sample else None
            if not devices and telemetry and telemetry.get("verified") is True:
                devices=telemetry.get("gpu_devices")
            groups=[json.loads(r["spec"]).get("resources",{}).get("gpu_placement")
                    for r in all_rows if r["mode"]=="cuda" and not r["released"]]
            reserved={i for group in groups if group for i in group}
            selection={"devices": [{**d,"reserved":d["uuid"] in reserved} for d in devices]
                        if isinstance(devices,list) else None,
                       "legacy_active":any(not group for group in groups),
                       "explicit_active":bool(reserved),
                       "exclusive_managed_groups":True, "per_device_reserves":True,
                       "gpu_restart_supported":True, "gpu_restart_in_progress":restarting_cuda}
        return {"manager_id": self.config["manager_id"], "models": models, "instances": instances, "context_override":True,
                "cuda_profiles":self.db_path is not None, "cuda_defaults":DEFAULT_PROFILE,
                "gpu_selection":selection,
                "gpu":self._gpu_for() if principal["allowed_slots"] else None,
                "enabled":self.db_path is not None,
                "control_models": principal.get("control_models") is True,
                "slots":[{**{k:v for k,v in item.items() if k!="creator"},
                          "authorized":item["slot_id"] in principal["allowed_slots"],
                          "model_key":item.get("model_key") if item["slot_id"] in principal["allowed_slots"] else None}
                         for item in definitions], "can_add_slot":self.db_path is not None and principal.get("control_models") is True}

    def _model_allowed(self,principal,key,mode):
        if type(key) is not str or key not in initial_catalogue() or mode not in ("cpu","cuda"):
            raise ControlError("invalid_model_or_mode",400)
        if principal.get("allowed_models") is not None and key not in principal["allowed_models"]:
            raise ControlError("model_not_authorized",403)

    def handle(self, principal, payload):
        self._auth(principal)
        principal=self.effective_principal(principal)
        op = payload.get("op") if type(payload) is dict else None
        if op == "restart":
            from restart_runtime import request
            return request(self, principal, payload)
        fields = {"start": {"op", "model_key", "mode", "request_id"},
                  "check": {"op", "model_key", "mode", "request_id"},
                  "stop": {"op", "instance_id", "request_id"},
                  "add_slot":{"op","request_id"},
                  "select":{"op","slot_id","model_key","mode","request_id"},
                  "cuda_settings":{"op","slot_id","model_key","cuda_profile","expected_revision","request_id"}}
        if (type(op) is not str or op not in fields or (not fields[op] <= set(payload) or set(payload)-fields[op]-({"slot_id","risk_ack","risk_token","context_tokens"} if op in ("start","check") else {"expected_revision"} if op=="select" else set()))
                or type(payload["request_id"]) is not str or not re.fullmatch(r"[a-f0-9]{32}", payload["request_id"])):
            raise ControlError("invalid_control_fields", 400)
        if "risk_ack" in payload and type(payload["risk_ack"]) is not bool:raise ControlError("invalid_risk_ack",400)
        context_tokens=payload.get("context_tokens")
        if "context_tokens" in payload and (type(context_tokens) is not int or not 1<=context_tokens<=999999):
            raise ControlError("invalid_context_tokens",400)
        if op=="cuda_settings":
            self._model_allowed(principal,payload["model_key"],"cuda")
            if payload["slot_id"] not in principal["allowed_slots"]:
                raise ControlError("slot_not_authorized",403)
            try:normalize(payload["cuda_profile"])
            except ValueError as error:raise ControlError(str(error),400) from None
        owner = principal["client_id"]
        fingerprint = json.dumps(payload, sort_keys=True)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._sync(db)
            rows = self._rows(db)
            definitions=self.registry.definitions(db)
            cross=db.execute("SELECT fingerprint FROM requests WHERE owner=? AND id=?",(owner,payload["request_id"])).fetchone() if op in ("select","add_slot","cuda_settings") else db.execute("SELECT fingerprint FROM slot_requests WHERE owner=? AND id=?",(owner,payload["request_id"])).fetchone()
            if cross:raise ControlError("request_id_conflict")
            if op in ("select","add_slot","cuda_settings"):
                if op=="select":self._model_allowed(principal,payload["model_key"],payload["mode"])
                try:
                    telemetry=self.backend.telemetry() if op=="add_slot" else {}
                    if op=="add_slot" and (telemetry.get("verified") is not True or type(telemetry.get("ports")) is not list
                            or not number(telemetry.get("sampled")) or not 0<=time.monotonic()-telemetry["sampled"]<=5):
                        raise ControlError("resource_telemetry_unknown",503)
                    result=self.registry.action(db,principal,payload,telemetry,rows)
                except PermissionError as error:raise ControlError(str(error),403) from None
                except ValueError as error:raise ControlError(str(error)) from None
                db.commit()
                return {"manager_id":self.config["manager_id"],**result}
            previous = db.execute("SELECT fingerprint,instance FROM requests WHERE owner=? AND id=?",
                                  (owner, payload["request_id"])).fetchone()
            if previous:
                if previous[0] != fingerprint:
                    raise ControlError("request_id_conflict")
                row = next(r for r in rows if r["instance_id"] == previous[1])
                if row["slot_id"] not in principal["allowed_slots"]:
                    raise ControlError("slot_not_authorized", 403)
                db.commit()
                return {"manager_id": self.config["manager_id"], **self._public(row, principal)}
            if op in ("start", "check"):
                key, mode = payload["model_key"], payload["mode"]
                self._model_allowed(principal,key,mode)
                if mode=="cuda" and self.gpu_restart_active(db):
                    raise ControlError("gpu_restart_in_progress")
                try:
                    telemetry = self.backend.telemetry()
                except Exception:
                    raise ControlError("resource_telemetry_unknown", 503) from None
                requested=payload.get("slot_id")
                if requested is not None:
                    if type(requested) is not str or not any(s["slot_id"]==requested for s in definitions):raise ControlError("unknown_slot",404)
                    if requested not in principal["allowed_slots"]:raise ControlError("slot_not_authorized",403)
                    if any(s["slot_id"]==requested and s["protected"] for s in definitions):raise ControlError("legacy_slot_protected",403)
                slot = next((s for s in definitions if (requested is None or s["slot_id"]==requested) and not s.get("protected")
                    and s["api_port"] != self.config.get("listen_port",8443)
                    and s["slot_id"] in principal["allowed_slots"]
                    and s["api_port"] not in telemetry["ports"]
                    and not any(r["slot_id"] == s["slot_id"] and not r["released"] for r in rows)), None)
                if slot is None:
                    raise ControlError("no_free_authorized_slot")
                identity=uuid.uuid4().hex
                spec = self._spec(slot,key,mode)
                cuda_profile=self.registry.cuda_profile(db,slot["slot_id"],key) if mode=="cuda" else None
                # Explicit selected-slot launches use the displayed defaults.
                # Unselected/automatic legacy calls retain their reviewed contract.
                if mode=="cuda" and cuda_profile is None and requested is not None and slot["model_key"]==key:
                    cuda_profile=dict(DEFAULT_PROFILE)
                assessment=self._gate(key,mode,telemetry,rows,context_tokens,cuda_profile,placement_check=True)
                if cuda_profile is not None:
                    spec=replace(spec,review={**spec.review,"launch":{**spec.review.get("launch",{}),"cuda_profile":cuda_profile}})
                if context_tokens is not None:
                    # Reuse the durable launch dictionary, so earlier runners can
                    # deserialize the same instance records during rollback.
                    spec = replace(spec,review={**spec.review,"launch":{**spec.review.get("launch",{}),"context_tokens":context_tokens}})
                spec = replace(spec,instance_id=identity,resources=assessment["policy"])
                try:
                    self.backend.preflight(spec)
                except ControlError:
                    raise
                except Exception as error:
                    reason = str(error)
                    if reason not in ("runtime_review_required", "runtime_or_model_changed",
                                      "cuda_runtime_or_measurement_unverified", "context_capacity_exceeded", "context_capacity_unknown",
                                      "gpu_selection_unavailable", "gpu_inventory_unknown", "invalid_gpu_ids",
                                      "gpu_reserve_invalid", "gpu_reserve_insufficient"):
                        reason = "runtime_preflight_unverified"
                    raise ControlError(reason) from None
                db.execute("INSERT OR REPLACE INTO model_checks VALUES(?,?,?,?)",(key,mode,json.dumps(self._spec(slot,key,mode).review,sort_keys=True),time.time()))
                if op == "check":
                    result={"manager_id":self.config["manager_id"],"state":"CHECKED","slot_id":slot["slot_id"],
                            **{k:assessment[k] for k in ("forecast","warnings","requires_ack","risk_ack_allowed")}}
                    if assessment["requires_ack"] and assessment["risk_ack_allowed"]:
                        result["risk_token"]=self.registry.risk_token(db,principal,slot["slot_id"],key,mode,assessment)
                    db.commit()
                    return result
                try:self.registry.confirm_risk(db,principal,payload,slot["slot_id"],assessment)
                except PermissionError as error:raise ControlError(str(error),403) from None
                except ValueError as error:raise ControlError(str(error)) from None
                if cuda_profile is not None:
                    db.execute("INSERT OR IGNORE INTO cuda_profiles VALUES(?,?,?)",
                               (slot["slot_id"],key,json.dumps(cuda_profile,sort_keys=True)))
                db.execute("UPDATE slots SET model_key=?,mode=?,revision=revision+1 WHERE slot_id=?",(key,mode,slot["slot_id"]))
                row = {"instance_id": identity, "slot_id": slot["slot_id"], "model_key": key,
                       "mode": mode, "owner": owner, "state": "STARTING", "released": False,
                       "reason": None, "created": time.time(), "spec": json.dumps(asdict(spec))}
                db.execute("INSERT INTO instances VALUES(?,?,?,?,?,?,?,?,?,?)", tuple(row[k] for k in
                    ("instance_id", "slot_id", "model_key", "mode", "owner", "state", "released", "spec", "reason", "created")))
            else:
                row = next((r for r in rows if r["instance_id"] == payload["instance_id"]), None)
                if not row or row["owner"] != owner or row["slot_id"] not in principal["allowed_slots"]:
                    raise ControlError("instance_not_authorized", 403)
                if db.execute("""SELECT 1 FROM restart_jobs WHERE (old_instance=? OR new_instance=?)
                    AND stage IN ('STOPPING','WAITING_RELEASE','CHECKING','STARTING')""",
                    (row["instance_id"],row["instance_id"])).fetchone():
                    raise ControlError("restart_in_progress")
                if row["released"] or row["state"] not in ("READY", "STARTING"):
                    raise ControlError("instance_not_stoppable")
                spec = RunnerSpec(**json.loads(row["spec"]))
                identity = row["instance_id"]
                if row["state"] == "STARTING":
                    # A reservation can precede the supervisor and its stop
                    # event. Accept STOP only after the backend verifies them.
                    try:
                        status = self.backend.status(spec, identity)
                    except Exception:
                        raise ControlError("instance_not_stoppable") from None
                    if status["state"] not in ("STARTING", "READY") or status.get("released") is not False:
                        raise ControlError("instance_not_stoppable")
                row["state"] = "STOPPING"
                db.execute("UPDATE instances SET state='STOPPING',created=? WHERE id=?", (time.time(), identity))
            db.execute("INSERT INTO requests VALUES(?,?,?,?)", (owner, payload["request_id"], fingerprint, identity))
            db.commit()
        def perform():
            expected_state = "STARTING" if op == "start" else "STOPPING"
            try:
                getattr(self.backend, op)(spec, identity)
                status=self.backend.status(spec,identity)
                with self.db() as db:
                    # A late START result must not overwrite an accepted STOP.
                    db.execute("UPDATE instances SET state=?,reason=?,released=? WHERE id=? AND state=? AND released=0",
                        (status["state"],status.get("reason"),int(status.get("released") is True),identity,expected_state))
                    db.commit()
            except Exception:
                # Never release a slot on an ambiguous launch/stop result.
                with self.db() as db:
                    db.execute("UPDATE instances SET state='ERROR',reason='runner_action_unconfirmed' WHERE id=? AND state=? AND released=0",
                        (identity,expected_state))
                    db.commit()
        self.dispatch(perform)
        return {"manager_id": self.config["manager_id"], **self._public(row, principal)}
