"""Windows OFFLINE. Real packaged Manager, synthetic Colibri/catalog and private certificates.
Run with host Python -B test_packaged_core.py DIST NEW_SCRATCH. No installed profile.
"""
import concurrent.futures
import hashlib
import re
import json
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import time
import unittest

DIST, OUT = map(lambda x: Path(x).resolve(), sys.argv[1:3])
del sys.argv[1:3]
OUT.mkdir()
RUNTIME = DIST / 'resources/python'
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from test_colibri2_runner import CLI_CONTRACT_SOURCE


def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


class Package(unittest.TestCase):
    def setUp(self):
        self.home = OUT / self._testMethodName
        self.root = self.home / 'manager-core-v1'
        self.home.mkdir()
        self.addCleanup(self.cleanup_core)
        engine = self.home / 'Движок'
        (engine / 'c').mkdir(parents=True)
        for marker in ('ULTRA-CONTROL.py', 'c/openai_server.py'):
            (engine / marker).touch()
        (engine / 'c/version.py').write_text("__version__='2.1.0'", 'utf8')
        self.cli = engine / 'c/coli'
        self.cli.write_text("import sys\nprint('colibri 2.1.0' if '--version' in sys.argv else "
                            "'serve --ctx --port --model')\nsys.exit(0)\n"+CLI_CONTRACT_SOURCE, 'utf8')
        models = self.home / 'Models'
        models.mkdir()
        self.fields = dict(manager_id='test', display_name='Проверка', colibri_root=str(engine),
            models_root=str(models), bind_host='127.0.0.1', listen_port=port(), allowed_client_ips=[],
            slots=[dict(slot_id='slot', api_port=port(), protected=False)], tls_mode='auto',
            cert_file='', key_file='', renew=False, client_id='', client_digest='', doctor_model='', doctor_engine='')

    def request(self, obj):
        data = obj if isinstance(obj, bytes) else json.dumps(dict(v=1, **obj)).encode()
        proc = subprocess.run([RUNTIME/'python.exe', '-I', '-B', RUNTIME/'core/desktop_host.py',
                               self.home, 'worker'], input=data+b'\n', capture_output=True, timeout=50)
        # Never dump raw stdout/stderr. Imports can fail before the startup handler.
        codes = re.findall(rb'^startup [a-z_]+ line [0-9]+ win32 (?:None|[0-9]+)\r?$', proc.stderr, re.M)
        frames = re.findall(rb'File "[^"\n]*?", line ([0-9]+), in ([a-zA-Z_<>]+)', proc.stderr)
        self.assertEqual(proc.returncode, 0, (codes[:1], frames[-5:]))
        return json.loads(proc.stdout)

    def state(self):
        return self.request(dict(op='read'))

    def act(self, op, before=None):
        state = before or self.state()
        args = dict(op=op, revision=state['revision'], instance=state['instance'])
        if op in ('save', 'check'):
            args['fields'] = self.fields
        return self.request(args)

    def cleanup_core(self):
        state = self.state()
        if state.get('state') == 'running':
            state = self.act('stop', state)
        self.assertEqual(state.get('state'), 'stopped')

    def save(self):
        data = self.act('save')
        self.assertNotIn('error', data)
        self.assertTrue(data['proof']['tls'])
        return data

    def test_strict_input_no_write(self):
        for raw in (b'{"v":1,"v":1,"op":"read"}', b'{"v":true,"op":"read"}',
                    b'{"v":1,"op":"kill"}', b'{"v":1,"op":"read","pid":4}'):
            self.assertIn('error', self.request(raw))
        self.fields['listen_port'] = self.fields['slots'][0]['api_port']
        self.assertIn('error', self.act('save'))
        self.assertFalse((self.root/'manager.json').exists())

    def test_inherited_directory_rejected_without_rewriting_acl(self):
        unsafe = self.home/'unprotected'
        (unsafe/'manager-core-v1').mkdir(parents=True)
        proc = subprocess.run([RUNTIME/'python.exe', '-I', '-B', RUNTIME/'core/desktop_host.py',
                               unsafe, 'worker'], input=b'{"v":1,"op":"read"}\n', capture_output=True, timeout=15)
        self.assertNotEqual(proc.returncode, 0)
        self.assertRegex(proc.stderr, rb'^startup private_acl[a-z_]* line [0-9]+ win32 None\s*$')
        self.assertTrue(json.loads(proc.stdout)["error"].startswith("private_acl"))
        self.assertEqual(list((unsafe/'manager-core-v1').iterdir()), [])

    def test_corrupt_config_recovery(self):
        self.save()
        config = self.root/'manager.json'
        original = config.read_bytes()
        config.write_bytes(b'{')
        self.assertIn('error', self.state())
        self.assertEqual(config.read_bytes(), b'{')
        config.write_bytes(original)
        self.assertTrue(self.state()['configured'])

    def test_native_descriptor_matrix(self):
        probe = Path(__file__).with_name('profile_probe.py')
        subprocess.run([RUNTIME/'python.exe', '-I', '-B', probe, self.home/'Путь с пробелами', 'candidate'],
                       check=True, timeout=30)

    def test_source_probe_is_real_and_empty_catalog_allowed(self):
        self.assertEqual(self.act('check')['proof']['models']['with_metadata_markers'], 0)
        self.cli.write_text('raise RuntimeError("PRIVATE")\n'+CLI_CONTRACT_SOURCE, 'utf8')
        self.assertEqual(self.act('save')['error'], 'colibri_probe_failed')
        self.assertFalse((self.root/'manager.json').exists())

    def test_bad_tls_no_overwrite_backup_rotation(self):
        saved = self.save()
        config = self.root/'manager.json'
        before = config.read_bytes()
        first = json.loads(before)
        self.fields.update(tls_mode='pem', cert_file=first['cert_file'], key_file=first['key_file'])
        self.assertTrue(self.act('check')['proof']['tls'])
        self.fields['bind_host'] = '127.0.0.2'
        self.assertEqual(self.act('save')['error'], 'invalid_tls')
        self.assertEqual(config.read_bytes(), before)
        self.fields.update(bind_host='127.0.0.1', tls_mode='auto', renew=True)
        second = self.save()
        self.assertNotEqual(second['proof']['tls'], saved['proof']['tls'])
        self.assertEqual(next(self.root.glob('backup-*.json')).read_bytes(), before)
        self.fields.update(tls_mode='pem', cert_file=second['certificate'])
        self.assertEqual(self.act('check')['error'], 'invalid_tls')

    def test_competing_start_identity_and_port(self):
        ready = self.save()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda _: self.act('start', ready), range(2)))
        self.assertEqual(sum(r.get('state') == 'running' for r in outcomes), 1)
        self.assertIn(next(r['error'] for r in outcomes if 'error' in r), ('action_busy','profile_changed'))
        state = self.state()
        record = self.root/'owner.json'
        original = record.read_bytes()
        try:
            for field in ('created_filetime', 'owner_sid', 'exe'):
                data = json.loads(original)
                data['identity'][field] = 1 if field == 'created_filetime' else 'foreign'
                record.write_text(json.dumps(data), 'utf8')
                self.assertEqual(self.act('stop', state)['error'], 'identity_mismatch')
            data = json.loads(original)
            data['port'] += 1
            record.write_text(json.dumps(data), 'utf8')
            self.assertEqual(self.act('stop', state)['error'], 'identity_mismatch')
        finally:
            record.write_bytes(original)
        self.assertEqual(self.state()['pid'], state['pid'])

    def test_conflict_after_save_and_stale_stop(self):
        self.save()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', self.fields['listen_port']))
            sock.listen()
            self.assertEqual(self.act('start')['error'], 'address_or_port_busy')
            self.assertEqual(self.state()['state'], 'stopped')
        one = self.act('start')
        two = self.act('restart')
        self.assertNotEqual(one['instance'], two['instance'])
        self.assertEqual(self.act('stop', one)['error'], 'profile_changed')
        self.assertEqual(self.state()['instance'], two['instance'])

    def test_pending_preserves_grants_and_unknown_settings(self):
        self.save()
        file = self.root/'manager.json'
        cfg = json.loads(file.read_bytes())
        cfg['extension'] = {'keep': True}
        file.write_text(json.dumps(cfg), 'utf8')
        self.act('start')
        self.fields.update(client_id='extra', client_digest=hashlib.sha256(b'x'*40).hexdigest())
        self.assertTrue(self.save()['pending'])
        self.fields.update(client_id='', client_digest='', display_name='Second edit')
        self.assertTrue(self.save()['pending'])
        self.assertNotEqual(json.loads(file.read_bytes())['display_name'], 'Second edit')
        restarted = self.act('restart')
        self.assertNotIn('error', restarted)
        self.assertFalse(restarted['pending'])
        cfg = json.loads(file.read_bytes())
        self.assertEqual(cfg['extension'], {'keep': True})
        self.assertEqual(cfg['display_name'], 'Second edit')
        self.assertCountEqual([x['client_id'] for x in cfg['clients']], ['extra','desktop-observer'])
        grant = next(x for x in cfg['clients'] if x['client_id'] == 'extra')
        self.assertEqual(grant['sha256'], hashlib.sha256(b'x'*40).hexdigest())
        self.assertEqual(grant['allowed_slots'], ['slot'])
        self.assertTrue(all(x['snapshot_only'] for x in cfg['clients']))

    def test_idle_tls_peer_does_not_prevent_stop(self):
        self.save()
        self.act('start')
        with socket.create_connection(('127.0.0.1', self.fields['listen_port']), timeout=4):
            time.sleep(.15)
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                stopped = pool.submit(self.act, 'stop')
                deadline = time.monotonic()+5
                while self.state()['state'] != 'draining' and time.monotonic()<deadline:
                    time.sleep(.05)
                self.assertEqual(self.state()['state'], 'draining')
                self.assertEqual(stopped.result(timeout=12)['state'], 'stopped')

    def test_ipv6_and_optional_doctor_failure(self):
        if not socket.has_ipv6:
            self.skipTest('No IPv6')
        self.fields.update(bind_host='::1', doctor_model='bad')
        saved = self.save()
        self.assertEqual(saved['proof']['doctor']['state'], 'unavailable')
        self.assertEqual(self.act('start')['state'], 'running')
        ctx = ssl.create_default_context(cafile=saved['certificate'])
        with socket.create_connection(('::1', self.fields['listen_port']), timeout=4) as raw:
            with ctx.wrap_socket(raw, server_hostname='::1') as tls:
                self.assertTrue(tls.version())

    def test_large_doctor_output_and_overflow(self):
        self.fields.update(doctor_model=str(self.home), doctor_engine=str(self.cli))
        for size, expected in ((160000, 'warning'), (9*1024*1024, 'unavailable')):
            self.cli.write_text("import json,sys\nif 'doctor' in sys.argv:\n"
                " print(json.dumps(dict(status='warning',checks=[dict(id='engine.binary',status='pass')],"
                f"plan='x'*{size})))\nelif '--version' in sys.argv: print('colibri 2.1.0')\n"
                "else: print('--model --port --ctx')\nsys.exit(0)\n"+CLI_CONTRACT_SOURCE, 'utf8')
            started = time.monotonic()
            result = self.act('check')['proof']['doctor']
            self.assertEqual(result['state'], expected)
            self.assertNotEqual(result.get('reason'), 'colibri_timeout')
            self.assertNotIn('plan', result)
            self.assertLess(time.monotonic()-started, 30)

    def test_windows_rename_contention(self):
        saved = self.save()
        file = self.root/'manager.json'
        self.fields['display_name'] = 'Replacement'
        with concurrent.futures.ThreadPoolExecutor(1) as pool:
            with file.open('rb'):
                pending = pool.submit(self.act, 'save', saved)
                deadline = time.monotonic()+12
                while time.monotonic()<deadline and not (list(self.root.glob('backup-*')) and list(self.root.glob('*.tmp'))):
                    time.sleep(.01)
                self.assertTrue(list(self.root.glob('*.tmp')))
                time.sleep(.1)
            self.assertEqual(pending.result()['fields']['display_name'], 'Replacement')
        self.assertFalse(list(self.root.glob('*.tmp')))


if __name__ == '__main__':
    unittest.main(verbosity=2)
