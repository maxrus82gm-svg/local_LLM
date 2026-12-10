"""Private v1 JSON-lines worker and detached owner for the existing Manager."""
from contextlib import contextmanager
import json
import logging
from logging.handlers import RotatingFileHandler
import msvcrt
import os
from pathlib import Path
import secrets
import subprocess
import sys
import threading
import time

import desktop_setup as setup
import desktop_tls
import live_manager
from private_profile import Profile
from setup_preflight import MAX_REQUEST_BYTES, Rejected, reject_constant, reject_duplicates


@contextmanager
def lock(p, name):
    """Kernel byte lock survives window closure, releases even on a crash."""
    path = p.root / name
    try:
        fd = p.create_file(path)
    except FileExistsError:
        p.verify(path)
        fd = os.open(path, os.O_RDWR | os.O_BINARY)
    with os.fdopen(fd, 'r+b') as file:
        p.verify(path)
        file.seek(0)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            yield False
        else:
            try:
                yield True
            finally:
                file.seek(0)
                msvcrt.locking(file.fileno(), msvcrt.LK_UNLCK, 1)


def observe(p, cfg):
    with lock(p, 'lifetime.lock') as free:
        if free:
            return 'stopped', None
    record = p.json('owner.json')
    if not cfg or record['phase'] not in ('running', 'draining'):
        return 'unknown', None
    n = p.native
    identity = record['identity']
    with n.process(identity['pid']) as h:
        if not (n.alive(h) and n.same(identity, n.identity(h)) and
                identity['owner_sid'] == p.sid and
                Path(identity['exe']) == Path(sys.executable) and
                record['host'] == cfg['bind_host'] and record['port'] == cfg['listen_port']):
            raise Rejected('identity_mismatch')
        if record['phase'] == 'draining':
            return 'draining', record
        owners = [x['pid'] for x in n.listeners(addresses=True)
                  if x['port'] == record['port'] and x['address'] == record['host']]
        if owners != [identity['pid']]:
            raise Rejected('listener_mismatch')
    return 'running', record


def serve(p, expected, instance):
    with lock(p, 'lifetime.lock') as free:
        if not free:
            return 3
        cfg = setup.load(p)
        if setup.revision(cfg) != expected:
            return 4
        stop = 'Global\\Neuropolis.Stop.' + secrets.token_hex(32)
        event = p.native.event(stop)
        record = dict(phase='starting', identity=p.identity, event=stop, instance=instance,
                      host=cfg['bind_host'], port=cfg['listen_port'])
        p.write('owner.json', record)
        log = RotatingFileHandler(p.root / 'core.log', maxBytes=2**20, backupCount=2, encoding='utf8')
        logging.basicConfig(level=logging.INFO, handlers=[log], format='%(asctime)s %(levelname)s %(message)s')

        def ready(server):
            def wait():
                if p.native.k.WaitForSingleObject(event, 0xffffffff) == 0:
                    try:
                        p.write('owner.json', dict(record, phase='draining'))
                    finally:
                        server.shutdown()
            threading.Thread(target=wait, daemon=True).start()
            p.write('owner.json', dict(record, phase='running'))

        try:
            live_manager.run(p.root / setup.CONFIG, on_listening=ready)
        except Exception as exc:
            logging.error('Core startup/service failure: %s', type(exc).__name__)
            return 5
        finally:
            p.native.close(event)
            log.close()
        return 0


def start(p, cfg):
    cfg = setup.activate(p, cfg)
    instance = secrets.token_hex(16)
    child = subprocess.Popen([sys.executable, '-I', '-B', str(Path(__file__).resolve()),
                              str(p.root.parent), 'serve', setup.revision(cfg), instance],
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, cwd=p.root, close_fds=True,
                             creationflags=subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP)
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        if child.poll() is not None:
            raise Rejected('startup_failed')
        try:
            state, record = observe(p, cfg)
            if state == 'running' and record['instance'] == instance and record['identity']['pid'] == child.pid:
                return
        except (OSError, ValueError, RuntimeError):
            pass  # The child may be between lock acquisition and publication.
        time.sleep(.06)
    raise Rejected('startup_unconfirmed')


def stop(p, record):
    n = p.native
    with n.process(record['identity']['pid']) as h:
        if not n.same(record['identity'], n.identity(h)):
            raise Rejected('identity_mismatch')
        n.signal_event(record['event'])
        if n.k.WaitForSingleObject(h, 15000) != 0:
            # Never kill a process or repeat a restart after an ambiguous result.
            raise Rejected('drain_pending')


def status(p, *, settings=False):
    cfg = setup.load(p)
    state, record = observe(p, cfg)
    result = dict(state=state, configured=bool(cfg), revision=setup.revision(cfg),
                  pending=bool(cfg and cfg['desktop'].get('pending')),
                  instance=record['instance'] if record else '', pid=record['identity']['pid'] if record else None)
    if settings:
        result['fields'] = setup.public(cfg)
        result['certificate'] = cfg['cert_file'] if cfg else ''
    if cfg:
        host = cfg['bind_host']
        address = '[' + host + ']' if ':' in host else host
        result['endpoint'] = 'https://' + address + ':' + str(cfg['listen_port'])
    if state == 'running' and not settings:
        try:
            result['_transport'] = dict(endpoint=result['endpoint'], manager_id=cfg['manager_id'],
                                        client_id=setup.VIEWER, token=setup.viewer_token(p),
                                        ca=desktop_tls.leaf(cfg['cert_file']))
        except (ValueError, OSError):
            result['transportError'] = 'tls_or_credentials'
    return result


def dispatch(p, req):
    if type(req) is not dict or type(req.get('v')) is not int or req['v'] != 1:
        raise Rejected('protocol')
    op = req.get('op')
    keys = {'v', 'op'}
    if op in ('read', 'status') and set(req) == keys:
        return status(p, settings=op == 'read')
    if op not in ('check', 'save', 'start', 'stop', 'restart'):
        raise Rejected('protocol')
    keys.update(('revision', 'instance'))
    if op in ('check', 'save'):
        keys.add('fields')
    if set(req) != keys:
        raise Rejected('protocol')
    with lock(p, 'action.lock') as free:
        if not free:
            raise Rejected('action_busy')
        cfg = setup.load(p)
        state, record = observe(p, cfg)
        if setup.revision(cfg) != req['revision'] or (record or {}).get('instance', '') != req['instance']:
            raise Rejected('profile_changed')
        if state not in ('running', 'stopped'):
            raise Rejected('action_busy')
        if op in ('check', 'save'):
            proof = setup.prepare(p, cfg, req['fields'], save=op == 'save', running=state == 'running')
            return dict(status(p, settings=True), proof=proof)
        if not cfg or (op == 'start') != (state == 'stopped'):
            raise Rejected('wrong_state')
        if op == 'restart':
            pending = cfg['desktop'].get('pending')
            candidate = setup.merge(cfg, pending) if pending else cfg
            desktop_tls.verify(candidate)
            setup.port_check(candidate, cfg)
        if op in ('stop', 'restart'):
            stop(p, record)
        if op in ('start', 'restart'):
            start(p, cfg)
        return status(p, settings=True)


def worker(p):
    while True:
        line = sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 1)
        if not line:
            return 0
        if len(line) > MAX_REQUEST_BYTES or not line.endswith(b'\n'):
            return 2
        try:
            req = json.loads(line.decode(), object_pairs_hook=reject_duplicates, parse_constant=reject_constant)
            result = dispatch(p, req)
        except Rejected as exc:
            result = dict(error=str(exc))
        except (ValueError, TypeError, KeyError, AttributeError, RecursionError):
            result = dict(error='invalid_fields')
        except Exception:
            result = dict(error='worker_failure')
        print(json.dumps(dict(v=1, **result), ensure_ascii=True), flush=True)


if __name__ == '__main__':
    try:
        profile = Profile(sys.argv[1])
    except Exception as exc:
        # Never pass exception text, paths, credentials or tracebacks to the UI/CI.
        code = str(exc) if isinstance(exc, Rejected) else 'profile_initialization'
        if code not in {'private_acl', 'private_acl_owner', 'private_acl_inheritance',
                        'private_acl_missing', 'private_acl_flags', 'private_acl_mask',
                        'private_acl_grant', 'linked_path', 'wrong_file_type'}:
            code = 'profile_initialization'
        import traceback
        frame = traceback.extract_tb(exc.__traceback__)[-1]
        print('startup', code, 'line', frame.lineno, 'win32', getattr(exc, 'winerror', None),
              file=sys.stderr, flush=True)
        if len(sys.argv) == 3 and sys.argv[2] == 'worker':
            if sys.stdin.buffer.readline(MAX_REQUEST_BYTES + 1):
                print(json.dumps(dict(v=1, error=code)), flush=True)
        sys.exit(1)
    if len(sys.argv) == 3 and sys.argv[2] == 'worker':
        sys.exit(worker(profile))
    if len(sys.argv) == 5 and sys.argv[2] == 'serve':
        sys.exit(serve(profile, *sys.argv[3:]))
    sys.exit(2)
