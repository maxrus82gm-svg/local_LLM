"""Ultra LLM Client: real multi-manager HTTPS read-only client.

No simulated states and no raw tokens embedded in source/config. Every Manager
profile has its own CA certificate and per-client token file outside the repo.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import re
import ssl
import time
import socket
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, HTTPSHandler, ProxyHandler, build_opener

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def load_profiles(config_path: Path) -> list[dict]:
    cfg = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(cfg, dict) or not isinstance(cfg.get("managers"), list):
        raise ValueError("Missing managers")
    if not cfg["managers"]:
        raise ValueError("No Managers configured")
    result, seen = [], set()
    for raw in cfg["managers"]:
        if not isinstance(raw, dict):
            raise ValueError("Invalid profile")
        mid = raw.get("manager_id")
        if not isinstance(mid, str) or not _ID.fullmatch(mid) or mid in seen:
            raise ValueError("Invalid/repeated manager_id")
        seen.add(mid)
        endpoint = raw.get("endpoint")
        if not isinstance(endpoint, str):
            raise ValueError("Missing endpoint")
        url = urlsplit(endpoint)
        try:
            port = url.port
        except ValueError as error:
            raise ValueError("Invalid manager port") from error
        if (url.scheme != "https" or not url.hostname or
                url.username or url.password or url.query or url.fragment or
                url.path not in ("", "/") or not port):
            raise ValueError("HTTPS host:port required")
        client_id = raw.get("client_id")
        if not isinstance(client_id, str) or not _ID.fullmatch(client_id):
            raise ValueError("Each Manager profile requires a client_id")
        row = {"manager_id": mid,
               "client_id": client_id,
               "display_name": str(raw.get("display_name", mid))[:80],
               "endpoint": f"https://{url.netloc}",
               "ca_cert": (config_path.parent / raw["ca_cert"]).resolve(),
               "token_file": (config_path.parent / raw["token_file"]).resolve()}
        result.append(row)
    return result


def connection_diagnostic(error):
    reason = error.reason if isinstance(error, URLError) else error
    if isinstance(reason, ssl.SSLCertVerificationError):
        return "tls_certificate"
    if isinstance(reason, ssl.SSLError):
        return "tls_handshake"
    if isinstance(reason, ConnectionRefusedError):
        return "tcp_refused"
    if isinstance(reason, TimeoutError):
        return "network_timeout"
    if isinstance(reason, socket.gaierror):
        return "dns_error"
    return "profile_or_response"


def _gpu_bytes(value):
    # Counts cross a JSON/JavaScript boundary. Preserve only exactly representable bytes.
    if type(value) not in (int, float) or not 0 <= value <= 2**53-1:
        return None
    return int(value) if int(value) == value else None


def _gpu_device(row, identity, name):
    device = {"device_id": identity, "name": name}
    for key in ("windows_luid", "id_scope", "utilization_source"):
        value = row.get(key)
        device[key] = value if isinstance(value, str) and len(value)<=128 else None
    for key in ("vram_total_bytes", "vram_used_bytes", "vram_free_bytes",
                "dedicated_total_bytes", "dedicated_used_bytes", "dedicated_free_bytes",
                "shared_limit_bytes", "shared_used_bytes"):
        device[key] = _gpu_bytes(row.get(key))
    load = row.get("utilization_pct")
    device["utilization_pct"] = load if type(load) in (int,float) and 0 <= load <= 100 else None
    temp = row.get("temperature_c")
    device["temperature_c"] = temp if type(temp) in (int,float) and 0 <= temp <= sys.float_info.max else None

    device["memory_source"] = "unknown"
    for prefix, source in (("vram", "NVML"), ("dedicated", "WDDM")):
        total, used, free = (device[f"{prefix}_{field}_bytes"] for field in ("total","used","free"))
        if total is not None:
            for field, value in (("used",used),("free",free)):
                if value is not None and value > total:
                    device[f"{prefix}_{field}_bytes"] = None
        if (device["memory_source"] == "unknown" and None not in (total,used,free)
                and used <= total - free):
            device["memory_source"] = source
    used, limit = device["shared_used_bytes"], device["shared_limit_bytes"]
    if used is not None and limit is not None and used > limit:
        device["shared_used_bytes"] = None
    return device


def _read_gpu(source, now):
    if source is None:
        return None
    result = dict(source) if isinstance(source, dict) else {}
    result["value"] = None
    stamp = result.get("sampled_at")
    if type(stamp) not in (int,float) or not 0 <= stamp <= sys.float_info.max:
        stamp = result["sampled_at"] = None
    state = result.get("state")
    if state != "live":
        result["state"] = state if state in ("stale","unavailable") else "unknown"
        return result
    result["state"] = "unknown"
    if stamp is None or stamp > now + 5:
        return result
    if stamp < now - 15:
        result["state"] = "stale"
        return result
    values = source.get("value")
    if not isinstance(values, list):
        return result
    ids, devices = set(), []
    for row in values:
        if not isinstance(row, dict):
            return result
        identity, name = row.get("device_id"), row.get("name")
        if not all(isinstance(s, str) and len(s)<=128 and s.strip() for s in (identity,name)):
            return result
        identity = identity.strip()
        if identity in ids:
            return result
        ids.add(identity)
        devices.append(_gpu_device(row,identity,name.strip()))
    result.update(state="live", value=devices)
    return result


def read_telemetry(payload, now):
    """Optional v1 extension. Keep old Managers readable and expire sources separately."""
    ext = payload.get("telemetry")
    if not isinstance(ext, dict) or ext.get("schema") != "neuropolis.telemetry.v1":
        return None
    def fresh(stamp, ttl):
        return type(stamp) in (float, int) and now-ttl <= stamp <= now+5
    if (ext.get("manager_id") != payload.get("manager_id") or
            ext.get("snapshot_utc") != payload.get("generated_at_utc") or not fresh(ext.get("sampled_at"), 30)):
        return None
    if not isinstance(payload.get("control"),dict) or not isinstance(payload["control"].get("slots"),list):
        return None
    result = dict(ext)
    cpu = ext.get("cpu")
    if isinstance(cpu, dict) and (cpu.get("state") != "live" or not fresh(cpu.get("sampled_at"),15)):
        result["cpu"] = dict(cpu, value=None, state="stale" if cpu.get("state")=="live" else cpu.get("state"))
    if "gpu" in ext:
        result["gpu"] = _read_gpu(ext["gpu"], now)
    control = payload.get("control") or {}
    allowed = {s.get("slot_id") for s in control.get("slots",[]) if isinstance(s,dict) and isinstance(s.get("slot_id"),str) and s.get("authorized") is True}
    visible = {(s.get("slot_id"),s.get("instance_id")) for s in payload["slots"]
               if isinstance(s,dict) and isinstance(s.get("slot_id"),str) and s.get("availability") != "denied"
               and (s.get("instance_id") is None or isinstance(s["instance_id"],str)) and s.get("slot_id") in allowed}
    engine = ext.get("engine")
    if isinstance(engine, dict) and isinstance(engine.get("slots"),list):
        result["engine"] = dict(engine, slots=[s for s in engine.get("slots",[]) if isinstance(s,dict)
                                and isinstance(s.get("slot_id"),str) and (s.get("instance_id") is None or isinstance(s["instance_id"],str))
                                and (s.get("slot_id"),s.get("instance_id")) in visible])
    else:
        return None
    return result


def fetch_one(profile: dict, timeout: float = 6.0, *, hardware_only=False) -> dict:
    row = {"manager_id": profile["manager_id"],
           "name": profile["display_name"],
           "endpoint": profile["endpoint"],
           "status": "unreachable", "data": None, "error": None}
    try:
        token = profile["token_file"].read_text(encoding="ascii").strip()
        if len(token) < 32:
            raise ValueError("Token too short")
        context = ssl.create_default_context(cafile=str(profile["ca_cert"]))
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        req = Request(profile["endpoint"] + ("/v1/snapshot/hardware" if hardware_only else "/v1/snapshot"),
                      headers={"Authorization": "Bearer " + token,
                               "Accept": "application/json"})
        # Ignore system HTTPS_PROXY: never send private Manager tokens to an unrelated proxy.
        opener = build_opener(ProxyHandler({}), HTTPSHandler(context=context))
        with opener.open(req, timeout=timeout) as response:
            if response.status != 200:
                raise ValueError("Unexpected response")
            payload = json.loads(response.read(256 * 1024))
        if (not isinstance(payload, dict) or
                payload.get("schema") != "ultra.manager.live.v1" or
                payload.get("source") != "LIVE_HOST" or
                payload.get("manager_id") != profile["manager_id"] or
                payload.get("viewer_id") != profile["client_id"] or
                payload.get("admission_enabled") is not False or
                payload.get("reservation_granted") is not False or
                not isinstance(payload.get("slots"), list) or
                not isinstance(payload.get("memory"), dict)):
            raise ValueError("Invalid Manager response")
        if "telemetry" in payload:
            extension = read_telemetry(payload,time.time())
            if extension is None:
                payload.pop("telemetry")
            else:
                payload["telemetry"] = extension
        row["data"] = payload
        row["status"] = "online"
    except HTTPError as error:
        if error.code == 503 and not hardware_only:
            return fetch_one(profile,timeout,hardware_only=True)
        row["error"] = ("unauthorized" if error.code == 401 else
                        "http_" + str(error.code))
    except (OSError, URLError, ssl.SSLError, ValueError, KeyError,
            json.JSONDecodeError) as error:
        row["error"] = "connection_or_config_error"
        row["diagnostic"] = connection_diagnostic(error)
        if row["diagnostic"] == "network_timeout" and not hardware_only:
            return fetch_one(profile,timeout,hardware_only=True)
    return row


def fetch_all(profiles: list[dict]) -> list[dict]:
    with ThreadPoolExecutor(max_workers=min(8, len(profiles))) as pool:
        return list(pool.map(fetch_one, profiles))


def main():
    parser = argparse.ArgumentParser(description="Live multi-Manager client")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    profiles = load_profiles(args.config.resolve())
    results = fetch_all(profiles)
    if args.json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
    else:
        for item in results:
            print(f"[{item['manager_id']}] {item['name']}: {item['status']}")
            if item["status"] != "online":
                print("  " + str(item["error"]))
                continue
            data = item["data"]
            memory = data.get("memory", {})
            print(f"  host={data.get('host')} RAM={memory.get('free_gib', '?')} GiB free")
            for slot in data["slots"]:
                names = ", ".join(slot.get("models", [])) or "—"
                print(f"  {slot['slot_id']}:{slot['api_port']} | "
                      f"{slot['engine_state']} | {slot['availability']} | {names}")
            for model in data.get("models", []):
                print(f"  disk: {model['directory_name']} [{model['evidence']}]")
    return 0 if all(x["status"] == "online" for x in results) else 2


if __name__ == "__main__":
    sys.exit(main())
