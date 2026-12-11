"""Map the wizard to live_manager's config. All secrets stay in the private profile."""
import copy
import hashlib
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import sys
import threading

import desktop_tls
from live_manager import validate_config
from setup_preflight import (Rejected, checked_stat, inspect_colibri, inspect_models,
                             local_path, prepare_candidate)

CONFIG = 'manager.json'
VIEWER = 'desktop-observer'
FIELDS = ('manager_id', 'display_name', 'colibri_root', 'models_root', 'bind_host',
          'listen_port', 'allowed_client_ips', 'slots')
OPTIONS = ('tls_mode', 'cert_file', 'key_file', 'renew', 'client_id', 'client_digest',
           'doctor_model', 'doctor_engine')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def revision(cfg):
    return digest(json.dumps(cfg, sort_keys=True).encode()) if cfg else ''


def load(p):
    if not (p.root / CONFIG).exists():
        return None
    cfg = p.json(CONFIG)
    if cfg.get('desktop', {}).get('version') != 1:
        raise Rejected('unknown_profile')
    return validate_config(cfg)


def public(cfg):
    if not cfg:
        return None
    current = cfg['desktop'].get('pending') or cfg
    data = {k: current[k] for k in FIELDS}
    data['slots'] = [{k: s.get(k, False) for k in ('slot_id', 'api_port', 'protected')}
                     for s in current['slots']]
    mode = current['desktop']['tls_mode']
    return dict(data, tls_mode=mode, renew=False, client_id='', client_digest='',
                doctor_model=current['desktop'].get('doctor_model', ''),
                doctor_engine=current['desktop'].get('doctor_engine', ''),
                cert_file=current['cert_file'] if mode == 'pem' else '',
                key_file=current['key_file'] if mode == 'pem' else '')


def probe(command, cwd, *, env=None, diagnostic=False):
    # Never use PATH, shell interpolation or inherited stdin. Drain a bounded
    # amount even when a broken launcher floods stdout. Only stop our own probe.
    limit = 8 * 1024 * 1024 if diagnostic else 65536
    with subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW) as child:
        output = []

        def drain():
            data = child.stdout.read(limit + 1)
            output.append(data)
            if len(data) > limit:
                # Do not leave a producer blocked on a full pipe until timeout.
                child.kill()

        thread = threading.Thread(target=drain, daemon=True)
        thread.start()
        try:
            if child.wait(timeout=30 if diagnostic else 12) not in ((0, 1) if diagnostic else (0,)):
                raise Rejected('colibri_probe_failed')
        except subprocess.TimeoutExpired:
            child.kill()
            raise Rejected('colibri_timeout') from None
        thread.join(1)
        if not output or len(output[0]) > limit:
            raise Rejected('colibri_probe_failed')
        return output[0]


def doctor(fields, command, cwd):
    """Optional Colibri diagnostic, independent of launch admission and model control."""
    model, engine = fields['doctor_model'], fields['doctor_engine']
    if not model and not engine:
        return None
    try:
        checked_stat(local_path(model), True)
        checked_stat(local_path(engine), False)
        raw = probe(command + ['doctor', '--model', model, '--json'], cwd,
                    env=dict(os.environ, COLI_ENGINE=engine), diagnostic=True)
        report = json.loads(raw)
        checks = {}
        for item in report['checks']:
            if (not re.fullmatch(r'[a-z0-9_.-]{1,60}', item['id'])
                    or item['status'] not in ('pass', 'warn', 'fail', 'skip')):
                raise ValueError()
            checks[item['id']] = item['status']
        if not checks or report['status'] not in ('ok', 'warning', 'error'):
            raise ValueError()
        return dict(state=report['status'], checks=checks)
    except Rejected as exc:
        return dict(state='unavailable', checks={}, reason=str(exc))
    except (OSError, ValueError, TypeError, KeyError):
        return dict(state='unavailable', checks={}, reason='diagnostic_unreadable')


def inspect(fields, cwd):
    engine = inspect_colibri(fields['colibri_root'])
    if engine['state'] == 'rejected':
        raise Rejected('colibri_' + engine['reason'])
    models = inspect_models(fields['models_root'])
    if models['state'] == 'rejected':
        raise Rejected('models_unavailable')
    launcher = local_path(fields['colibri_root']) / 'c' / 'coli'
    command = [sys.executable, '-I', '-B', str(launcher)]
    version = probe(command + ['--version'], cwd).strip()
    if version != b'colibri 2.1.0':
        raise Rejected('colibri_version_mismatch')
    help_text = probe(command + ['serve', '--help'], cwd)
    if not all(x in help_text for x in (b'--model', b'--port', b'--ctx')):
        raise Rejected('colibri_probe_failed')
    return dict(version=version.decode(), models=models, doctor=doctor(fields, command, cwd))


def port_check(cfg, running=None):
    if running and all(cfg[k] == running[k] for k in ('bind_host', 'listen_port')):
        return 'owned'
    family = socket.AF_INET6 if ':' in cfg['bind_host'] else socket.AF_INET
    try:
        with socket.socket(family) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            sock.bind((cfg['bind_host'], cfg['listen_port']))
    except OSError:
        raise Rejected('address_or_port_busy') from None
    return 'available'


def viewer_token(p, create=False):
    if create and not (p.root / 'viewer.key').exists():
        p.write('viewer.key', secrets.token_urlsafe(48).encode())
    return p.read('viewer.key').decode('ascii')


def merge(cfg, desired):
    """Apply just wizard-owned fields. Preserve grants, roles and advanced settings."""
    result = copy.deepcopy(cfg or {})
    old_slots = {s['slot_id']: s for s in result.get('slots', [])}
    result.update({k: desired[k] for k in (*FIELDS, 'cert_file', 'key_file')})
    result['slots'] = [{**old_slots.get(s['slot_id'], {}), **s} for s in desired['slots']]
    result['desktop'] = desired['desktop']
    grants = [c for c in result.get('clients', []) if c['client_id'] != VIEWER]
    for grant in desired['clients']:
        if any(c['client_id'] == grant['client_id'] for c in grants):
            raise Rejected('client_exists')
        grants.append(grant)
    result['clients'] = grants
    result.setdefault('control', {'owner_go': False})
    try:
        return validate_config(result)
    except ValueError:
        raise Rejected('core_config_rejected') from None


def commit(p, old, updated):
    if revision(load(p)) != revision(old):
        raise Rejected('profile_changed')
    if old:
        p.write('backup-' + secrets.token_hex(10) + '.json', p.read(CONFIG))
    p.write(CONFIG, updated)
    if load(p) != updated:
        raise Rejected('readback_failed')


def prepare(p, old, fields, *, save, running):
    if (type(fields) is not dict or set(fields) != set(FIELDS + OPTIONS)
            or fields['tls_mode'] not in ('auto', 'pem') or type(fields['renew']) is not bool
            or any(type(fields[k]) is not str for k in OPTIONS if k != 'renew')):
        raise Rejected('invalid_fields')
    host = str(ipaddress.ip_address(fields['bind_host']))
    if '%' in host or type(fields['allowed_client_ips']) is not list:
        raise Rejected('invalid_fields')
    desired = {k: fields[k] for k in FIELDS}
    desired['bind_host'] = host
    desired['allowed_client_ips'] = list(dict.fromkeys([host, *fields['allowed_client_ips']]))
    slots = [s['slot_id'] for s in fields['slots']]
    token = viewer_token(p, create=True) if save or old else secrets.token_urlsafe(48)
    grants = [dict(client_id=VIEWER, sha256=digest(token.encode()), allowed_slots=slots)]
    if fields['client_id'] or fields['client_digest']:
        grants.append(dict(client_id=fields['client_id'], sha256=fields['client_digest'], allowed_slots=slots))
    mode = fields['tls_mode']
    previous = (old['desktop'].get('pending') or old) if old else None
    reuse = (previous and previous['desktop']['tls_mode'] == 'auto'
             and previous['bind_host'] == host and not fields['renew'])
    generate = mode == 'auto' and not reuse
    if mode == 'pem':
        cert, key = fields['cert_file'], fields['key_file']
    elif reuse:
        cert, key = previous['cert_file'], previous['key_file']
    else:
        cert, key = str(p.root / 'new.pem'), str(p.root / 'new.key')
    desired.update(cert_file=cert, key_file=key, clients=grants)
    prepare_candidate(desired)
    for grant in grants:
        grant['snapshot_only'] = True
    # A second edit before restart must retain newly requested client grants.
    if old and old['desktop'].get('pending'):
        grants.extend(c for c in previous['clients'] if c['client_id'] != VIEWER)
    desired['desktop'] = dict(version=1, tls_mode=mode, doctor_model=fields['doctor_model'],
                              doctor_engine=fields['doctor_engine'])
    candidate = merge(old, desired)
    port = port_check(candidate, old if running else None)
    proof = inspect(fields, p.root)
    desired["desktop"]["verified_cli"] = proof["version"]
    candidate = merge(old, desired)
    if generate and save:
        desired['cert_file'], desired['key_file'] = desktop_tls.issue(p, host)
        candidate = merge(old, desired)
    proof.update(port=port, tls=None if generate and not save else desktop_tls.verify(candidate))
    if save:
        if running:
            candidate = copy.deepcopy(old)
            candidate['desktop']['pending'] = desired
        commit(p, old, candidate)
    return proof


def activate(p, cfg):
    pending = cfg['desktop'].get('pending')
    candidate = merge(cfg, pending) if pending else cfg
    desktop_tls.verify(candidate)
    port_check(candidate)
    if pending:
        commit(p, cfg, candidate)
    return candidate
