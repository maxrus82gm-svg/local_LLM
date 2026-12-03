"""MGUI-03B offline setup preflight, not a launch or activation command.

The caller supplies explicitly selected local directories or a fresh configuration
candidate. Existing runner/core validation is authoritative. Never import or execute
selected Colibri files, read weights, create a profile, bind a socket or start a model.
A source check is not a runtime review, TLS check, resource admission or LIVE GO.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
import stat
import sys

from colibri2_runner import StartDenied, verified_cli
from live_manager import validate_config

SCHEMA_VERSION = 1
MAX_REQUEST_BYTES = 65536
MAX_SOURCE_BYTES = 4 * 1024 * 1024
MAX_MODEL_DIRS = 100
MAX_ENTRIES = 4096
_REQUIRED_FIELDS = {
    "manager_id", "display_name", "colibri_root", "models_root",
    "cert_file", "key_file", "bind_host", "listen_port", "slots",
    "allowed_client_ips", "clients",
}
_SLOT_FIELDS = {"slot_id", "api_port", "protected"}
_CLIENT_FIELDS = {"client_id", "sha256", "allowed_slots"}
_RESERVED = re.compile(r"^(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])(?:\.|$)", re.I)


class Rejected(ValueError):
    """Fixed safe reason, never an exception containing a user path."""


def local_path(value):
    """Syntactic local-path validation; does not touch the filesystem."""
    if (type(value) is not str or not value or len(value) > 1024
            or value != value.strip() or any(ord(c) < 32 for c in value)):
        raise Rejected("invalid_local_path")
    if os.name == "nt":
        if not re.match(r"^[A-Za-z]:[\\/]", value) or re.search(r'[<>:"|?*]', value[2:]):
            raise Rejected("invalid_local_path")
        parts = re.split(r"[\\/]", value[2:])
        if any(p in (".", "..") or p.endswith((".", " ")) or _RESERVED.match(p) for p in parts):
            raise Rejected("invalid_local_path")
    elif value.startswith("//") or any(p in (".", "..") for p in value.split("/")):
        raise Rejected("invalid_local_path")
    path = Path(value)
    if not path.is_absolute():
        raise Rejected("invalid_local_path")
    return path


def is_link(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def checked_stat(path, directory):
    # Reject every existing reparse/link component; never resolve through it.
    for parent in reversed(path.parents):
        info = parent.lstat()
        if is_link(info):
            raise Rejected("linked_path")
        if not stat.S_ISDIR(info.st_mode):
            raise Rejected("wrong_file_type")
    info = path.lstat()
    if is_link(info):
        raise Rejected("linked_path")
    if not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode)):
        raise Rejected("wrong_file_type")
    return info


def bounded_source(path):
    before = checked_stat(path, False)
    if before.st_nlink != 1 or before.st_size > MAX_SOURCE_BYTES:
        raise Rejected("unsafe_source_file")
    # Check the opened file identity too. These checks are not a sandbox against
    # a concurrently malicious filesystem; the future trusted GUI worker must
    # impose a deadline and the launch admission must repeat the runtime review.
    with path.open("rb") as stream:
        actual = os.fstat(stream.fileno())
        if (is_link(actual) or not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1
                or actual.st_size > MAX_SOURCE_BYTES
                or (actual.st_dev, actual.st_ino) != (before.st_dev, before.st_ino)):
            raise Rejected("unsafe_source_file")
        data = stream.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise Rejected("unsafe_source_file")
    return data.decode("utf-8-sig")


class SourcePair:
    """Supply bounded source strings to the exact existing runner AST verifier."""

    def __init__(self, source, version):
        self.source = source
        self.version = version

    def read_text(self, *, encoding):
        if encoding != "utf-8-sig":
            raise Rejected("unexpected_source_encoding")
        return self.source

    def with_name(self, name):
        if name != "version.py":
            raise Rejected("unexpected_source_name")
        return SourcePair(self.version, self.version)


def inspect_colibri(value):
    try:
        root = local_path(value)
        checked_stat(root, True)
        checked_stat(root / "c", True)
        for marker in ("c/openai_server.py", "ULTRA-CONTROL.py"):
            checked_stat(root / marker, False)
        launcher = bounded_source(root / "c" / "coli")
        version = bounded_source(root / "c" / "version.py")
        verified_cli(SourcePair(launcher, version))
        return {"state": "source_contract_present", "expected_version": "2.1.0",
                "runtime_verified": False}
    except StartDenied as error:
        # Use fixed codes, never return the source, paths or raw exceptions.
        reason = ("version_mismatch" if str(error) == "Expected verified Colibri 2.1.0 source"
                  else "cli_contract_mismatch")
    except Rejected as error:
        reason = str(error)
    except (FileNotFoundError, NotADirectoryError):
        reason = "layout_missing"
    except (SyntaxError, UnicodeError, RecursionError, ValueError):
        reason = "invalid_source"
    except OSError:
        reason = "folder_unavailable"
    return {"state": "rejected", "reason": reason, "runtime_verified": False}


class EntryBudget:
    def __init__(self):
        self.remaining = MAX_ENTRIES
        self.complete = True

    def entries(self, directory):
        with os.scandir(directory) as entries:
            for entry in entries:
                if self.remaining == 0:
                    self.complete = False
                    return
                self.remaining -= 1
                yield entry


def inspect_models(value):
    """Only immediate model folders, and the same marker shapes as live_manager.

    Count regular *.gguf or *.colibri/config.json markers, without reading them.
    No recursive traversal, filenames, sizes, model load or compatibility claim.
    """
    try:
        root = local_path(value)
        checked_stat(root, True)
        budget = EntryBudget()
        count = metadata = linked = 0
        for model in budget.entries(root):
            info = model.stat(follow_symlinks=False)
            if is_link(info):
                linked += 1
                continue
            if not stat.S_ISDIR(info.st_mode):
                continue
            if count == MAX_MODEL_DIRS:
                budget.complete = False
                break
            count += 1
            detected = False
            for entry in budget.entries(model.path):
                item = entry.stat(follow_symlinks=False)
                if is_link(item):
                    linked += 1
                    continue
                suffix = Path(entry.name).suffix.casefold()
                if suffix == ".gguf" and stat.S_ISREG(item.st_mode):
                    detected = True
                    continue
                if suffix == ".colibri" and stat.S_ISDIR(item.st_mode):
                    # Only one extra directory and one fixed marker; no glob recursion.
                    try:
                        marker = (Path(entry.path) / "config.json").lstat()
                    except FileNotFoundError:
                        continue
                    if is_link(marker):
                        linked += 1
                    elif stat.S_ISREG(marker.st_mode):
                        detected = True
            metadata += int(detected)
            if not budget.complete:
                break
        return {"state": "inventory_observed", "directories": count,
                "with_metadata_markers": metadata, "linked_entries_skipped": linked,
                "complete": budget.complete, "model_compatibility_verified": False}
    except Rejected as error:
        reason = str(error)
    except OSError:
        reason = "folder_unavailable"
    return {"state": "rejected", "reason": reason, "model_compatibility_verified": False}


def prepare_candidate(raw):
    """Return a fresh normalized in-memory core config; never write it.

    Initial scope: explicitly supplied slots, TLS paths, private/loopback bind,
    allowlist and credential digests. No imported settings, token plaintext,
    VPN, runtime reviews, control privileges or implicit legacy slots.
    """
    if type(raw) is not dict or set(raw) != _REQUIRED_FIELDS:
        raise Rejected("invalid_candidate_fields")
    candidate = copy.deepcopy(raw)
    for field in ("colibri_root", "models_root", "cert_file", "key_file"):
        local_path(candidate[field])
    if local_path(candidate["cert_file"]) == local_path(candidate["key_file"]):
        raise Rejected("tls_paths_must_differ")
    for field in ("slots", "allowed_client_ips", "clients"):
        rows = candidate[field]
        if type(rows) is not list or not 1 <= len(rows) <= 100:
            raise Rejected("invalid_candidate_collection")
    for slot in candidate["slots"]:
        if type(slot) is not dict or set(slot) != _SLOT_FIELDS:
            raise Rejected("invalid_slot_fields")
    for client in candidate["clients"]:
        if type(client) is not dict or set(client) != _CLIENT_FIELDS:
            raise Rejected("invalid_client_fields")
        allowed = client["allowed_slots"]
        if (type(allowed) is not list or len(allowed) > 100
                or any(type(x) is not str for x in allowed) or len(set(allowed)) != len(allowed)):
            raise Rejected("invalid_client_access")
        client.update(pairing_admin=False, control_models=False)
    candidate["control"] = {"owner_go": False}
    try:
        return validate_config(candidate)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise Rejected("core_config_rejected") from None


def dispatch(request):
    if type(request) is not dict or type(request.get("schema_version")) is not int or request["schema_version"] != SCHEMA_VERSION:
        raise Rejected("invalid_request")
    operation = request.get("operation")
    if operation == "inspect_roots" and set(request) == {"schema_version", "operation", "colibri_root", "models_root"}:
        return {"schema_version": SCHEMA_VERSION, "operation": operation,
                "colibri": inspect_colibri(request["colibri_root"]),
                "models": inspect_models(request["models_root"]), "activation": "not_authorized"}
    if operation == "validate_candidate" and set(request) == {"schema_version", "operation", "candidate"}:
        prepare_candidate(request["candidate"])
        # The GUI never receives credential digests or TLS paths back from this probe.
        return {"schema_version": SCHEMA_VERSION, "operation": operation,
                "state": "schema_valid", "activation": "not_authorized",
                "tls_verified": False, "port_availability_verified": False}
    raise Rejected("invalid_request")


def reject_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Rejected("duplicate_json_key")
        result[key] = value
    return result


def reject_constant(_value):
    raise Rejected("invalid_json")


def main():
    """Bounded stdin/stdout protocol for a future trusted main-process worker."""
    try:
        payload = sys.stdin.buffer.read(MAX_REQUEST_BYTES + 1)
        if len(payload) > MAX_REQUEST_BYTES:
            raise Rejected("request_too_large")
        request = json.loads(payload.decode("utf-8"), object_pairs_hook=reject_duplicates,
                             parse_constant=reject_constant)
        result = dispatch(request)
        code = 0
    except Rejected as error:
        result = {"schema_version": SCHEMA_VERSION, "state": "rejected",
                  "reason": str(error), "activation": "not_authorized"}
        code = 2
    except (ValueError, TypeError, UnicodeError, RecursionError):
        result = {"schema_version": SCHEMA_VERSION, "state": "rejected",
                  "reason": "invalid_request", "activation": "not_authorized"}
        code = 2
    print(json.dumps(result, ensure_ascii=True, separators=(",", ":")))
    return code


if __name__ == "__main__":
    sys.exit(main())
