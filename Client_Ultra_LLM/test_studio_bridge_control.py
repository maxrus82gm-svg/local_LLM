"""Isolated real HTTP lifecycle tests; no production profile or Manager."""
from http.server import ThreadingHTTPServer
import http.client
import json
import os
import socket
from pathlib import Path
import tempfile
import threading
import time
import unittest

from bridge_runtime import ClientBridge, StudioBridgeControl, DISCOVERY_NAME, TOKEN_NAME, IDENTITY_NAME, OPT_IN_NAME, _studio_private
from test_client_bridge import PROFILES, snapshot
import web_client


class StudioBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name).resolve()
        if os.name == "nt":
            # Inherited TEMP ACLs are not equivalent to a private Client
            # profile. Exercise the real first-run preparation on an empty
            # child; never alter TEMP itself or an existing user profile.
            self.folder = web_client.ensure_private_dir(self.folder / "private")
        else:
            self.folder.chmod(0o700)
        # Explicit fixture ACL injection for portable unit tests; physical ACL
        # is separately exercised by the source Chrome fixture on Windows.
        self.reject_acl = False
        self.offline = False
        self.factory_calls = 0
        self.inference_calls = []
        self.port = 0
        self.controller = self.new_controller()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), web_client.make_handler(
            self.folder, lambda: self.port, "fixture-csrf", studio_bridge=self.controller))
        self.server.daemon_threads = True
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.shutdown)

    def shutdown(self):
        self.controller.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(3)
        self.assertEqual(self.inference_calls, [])

    def security(self, folder, files=()):
        if self.reject_acl:
            raise PermissionError("fixture_acl_denied")
        for p in files:
            if not p.is_file():
                raise PermissionError("fixture_missing")

    def factory(self, folder):
        self.factory_calls += 1
        def get(profile):
            if self.offline:
                raise OSError("offline fixture")
            return snapshot(profile)
        def forbidden_inference(*args, **kwargs):
            self.inference_calls.append(True)
            raise AssertionError("recovery must not dispatch inference or cancellation")
        return ClientBridge(folder, profiles=lambda: PROFILES, snapshot=get, initial_permissions=("read",),
                            stream=forbidden_inference, cancel=forbidden_inference,
                            poll_interval=0.15, poll_stagger=0.01)

    def new_controller(self, *, recovery_guard=True):
        return StudioBridgeControl(self.folder, lambda: self.port, factory=self.factory,
                                   security=self.security, recovery_guard=recovery_guard)

    def request(self, action, *, confirmed=None, csrf="fixture-csrf", origin=True):
        data = {"action": action}
        if confirmed is not None:
            data["confirmed"] = confirmed
        headers = {"Content-Type":"application/json", "X-Ultra-CSRF":csrf}
        if origin:
            headers["Origin"] = "http://127.0.0.1:" + str(self.port)
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            conn.request("POST", "/api/studio-bridge", json.dumps(data), headers)
            r = conn.getresponse()
            return r.status, json.loads(r.read())
        finally:
            conn.close()

    def enable(self):
        code, data = self.request("enable", confirmed=True)
        self.assertEqual(code, 200)
        self.assertEqual(data["state"], "unverified")
        self.assertTrue(data["enabled"])
        return data

    @unittest.skipUnless(os.name == "nt", "Windows native ACL")
    def test_prepared_profile_allows_native_owner_and_atomic_replace(self):
        from bridge_runtime import _private_replace
        path = self.folder / "atomic-owner-fixture"
        for value in (b"first", b"second", b"third"):
            _private_replace(path, value, current_owner=True)
            _studio_private(self.folder, [path])
            self.assertEqual(path.read_bytes(), value)

    def test_startup_discovery_waits_for_http_loop(self):
        from unittest.mock import patch
        entered, release, published = threading.Event(), threading.Event(), threading.Event()
        folder = self.folder / "startup-fixture"
        folder.mkdir()
        if os.name != "nt":
            folder.chmod(0o700)
        servers, errors = [], []
        real_server = web_client.ExclusiveClientServer
        class DelayedServer(real_server):
            def serve_forever(self, *args, **kwargs):
                entered.set()
                if not release.wait(8):
                    raise AssertionError("startup barrier expired")
                return super().serve_forever(*args, **kwargs)
        def new_server(*args, **kwargs):
            server = DelayedServer(*args, **kwargs)
            servers.append(server)
            return server
        def factory(path):
            bridge = ClientBridge(path, profiles=lambda: [], initial_permissions=("read",))
            publish = bridge.publish
            def marked(port):
                publish(port)
                published.set()
            bridge.publish = marked
            return bridge
        def control(path, port_getter):
            return StudioBridgeControl(path, port_getter, factory=factory,
                                       security=self.security)
        def run():
            try:
                web_client.run_server(folder, open_browser=False, enable_bridge=True)
            except Exception as exc:
                errors.append(type(exc).__name__)
        with patch.object(web_client,"ensure_private_dir",return_value=folder), \
             patch.object(web_client,"_instance_mutex",return_value=(None,False)), \
             patch.object(web_client,"ExclusiveClientServer",side_effect=new_server), \
             patch.object(web_client,"StudioBridgeControl",side_effect=control):
            thread = threading.Thread(target=run, daemon=True)
            thread.start()
            try:
                self.assertTrue(entered.wait(3))
                self.assertFalse((folder/DISCOVERY_NAME).exists(),
                                 "Discovery published before HTTP loop readiness")
                release.set()
                self.assertTrue(published.wait(5))
                d = json.loads((folder/DISCOVERY_NAME).read_bytes())
                conn = http.client.HTTPConnection("127.0.0.1",int(d["origin"].rsplit(":",1)[1]),timeout=2)
                try:
                    conn.request("GET","/bridge/v1/health",headers={
                        "Authorization":"Bearer "+(folder/TOKEN_NAME).read_text().strip()})
                    response=conn.getresponse()
                    self.assertEqual(response.status,200)
                    response.read()
                finally:
                    conn.close()
            finally:
                release.set()
                if servers:
                    servers[0].shutdown()
                thread.join(5)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors,[])
            self.assertFalse((folder/DISCOVERY_NAME).exists())

    def test_startup_abort_preserves_preexisting_discovery(self):
        from unittest.mock import patch
        folder=self.folder/"startup-abort-fixture"
        folder.mkdir()
        if os.name!="nt":
            folder.chmod(0o700)
        sentinel=folder/DISCOVERY_NAME
        sentinel.write_bytes(b"untouched previous descriptor")
        class FailedServer(web_client.ExclusiveClientServer):
            def serve_forever(self,*args,**kwargs):
                raise RuntimeError("synthetic start failure")
        def control(path,port_getter):
            return StudioBridgeControl(path,port_getter,factory=self.factory,
                                       security=self.security)
        before=self.factory_calls
        with patch.object(web_client,"ensure_private_dir",return_value=folder), \
             patch.object(web_client,"_instance_mutex",return_value=(None,False)), \
             patch.object(web_client,"ExclusiveClientServer",FailedServer), \
             patch.object(web_client,"StudioBridgeControl",side_effect=control):
            with self.assertRaisesRegex(RuntimeError,"HTTP loop not ready"):
                web_client.run_server(folder,open_browser=False,enable_bridge=True)
        self.assertEqual(sentinel.read_bytes(),b"untouched previous descriptor")
        self.assertFalse((folder/".web-client.port").exists())
        self.assertEqual(self.factory_calls,before)

    def test_opt_in_verification_copy_fields_and_disable(self):
        sentinel = self.folder / "managers.json"
        sentinel.write_bytes(b'{"managers":[]}')
        history = self.folder / "existing-history-fixture"
        history.write_bytes(b"saved history")
        self.assertEqual(self.request("status")[1]["state"], "disabled")
        self.assertEqual(self.request("enable")[0], 400)
        self.assertEqual(self.request("enable", confirmed=True, csrf="wrong")[0], 403)
        self.assertEqual(self.request("enable", confirmed=True, origin=False)[0], 403)
        self.assertFalse((self.folder / DISCOVERY_NAME).exists())
        data = self.enable()
        self.assertEqual(data["profile_path"], str(self.folder))
        self.assertRegex(data["bridge_id"], r"^[a-f0-9]{32}$")
        secret = (self.folder / TOKEN_NAME).read_text()
        self.assertNotIn(secret, json.dumps(data))
        self.assertEqual(self.request("enable", confirmed=True)[1]["bridge_id"], data["bridge_id"])
        self.assertEqual(self.factory_calls, 1)
        _, checked = self.request("check")
        self.assertEqual(checked["state"], "verified")
        self.assertTrue(checked["checked_at"])
        self.assertNotIn(secret, json.dumps(checked))
        cat = self.controller._get("/bridge/v1/models", secret)
        self.assertEqual(len(cat["targets"]), 2)
        self.assertEqual(self.controller.bridge.permissions, ("read",))
        self.assertEqual(self.request("disable", confirmed=True)[1]["state"], "disabled")
        self.assertFalse((self.folder / DISCOVERY_NAME).exists())
        self.assertEqual(sentinel.read_bytes(), b'{"managers":[]}')
        self.assertEqual(history.read_bytes(), b"saved history")
        self.assertEqual(json.loads((self.folder / OPT_IN_NAME).read_bytes()), {"enabled":False})

    def test_restore_and_explicit_disable_beats_legacy_flag(self):
        initial = self.enable()
        old_launch = self.controller.bridge.launch_id
        self.controller.close()
        reopened = self.new_controller()
        reopened.restore()
        self.assertEqual(reopened.public()["bridge_id"], initial["bridge_id"])
        self.assertNotEqual(reopened.bridge.launch_id, old_launch)
        self.assertEqual(reopened.public()["state"], "unverified")
        reopened.command({"action":"disable", "confirmed":True})
        reopened.close()
        again = self.new_controller()
        again.restore(legacy_opt_in=True)
        self.assertEqual(again.public()["state"], "disabled")

    def test_corrupt_discovery_identity_and_acl_fail_closed(self):
        self.enable()
        path = self.folder / DISCOVERY_NAME
        raw = path.read_bytes()
        path.write_bytes(b"not json")
        self.assertEqual(self.request("check")[1]["state"], "error")
        self.assertIsNone(self.request("status")[1]["profile_path"])
        path.write_bytes(raw)
        identity = self.folder / IDENTITY_NAME
        original = identity.read_bytes()
        changed = json.loads(original)
        changed["bridge_id"] = "1" * 32
        identity.write_text(json.dumps(changed))
        self.assertEqual(self.request("check")[1]["state"], "error")
        identity.write_bytes(original)
        self.reject_acl = True
        self.assertEqual(self.request("check")[1]["state"], "error")
        self.reject_acl = False
        self.assertEqual(self.request("check")[1]["state"], "verified")

    def test_degraded_unavailable_and_no_restart_during_activity(self):
        self.enable()
        self.offline = True
        b = self.controller.bridge
        deadline = time.monotonic()+3
        with b._changed:
            while not b.manager_state or any(v!="offline" for v in b.manager_state.values()):
                remaining=deadline-time.monotonic()
                self.assertGreater(remaining,0)
                b._changed.wait(remaining)
        self.assertEqual(self.request("check")[1]["state"], "degraded")
        b.active["fixture"] = {}
        self.assertEqual(self.request("disable", confirmed=True)[0], 409)
        self.assertIs(self.controller.bridge, b)
        b.active.clear()
        self.controller.inflight = 1
        self.assertEqual(self.request("disable", confirmed=True)[0], 409)
        self.controller.inflight = 0
        self.assertEqual(self.request("disable", confirmed=True)[1]["state"], "disabled")
        self.assertEqual(self.request("check")[0], 409)

    def test_disable_revokes_route_even_when_persistence_fails(self):
        self.enable()
        self.reject_acl = True
        code, data = self.request("disable", confirmed=True)
        self.assertEqual(code, 200)
        self.assertFalse(data["enabled"])
        self.assertEqual(data["error"], "disable_not_persisted")
        self.assertIsNone(self.controller.bridge)

    def test_diagnostics_never_expose_exception_details(self):
        from unittest.mock import patch
        from bridge_runtime import _studio_diagnostic
        secret = "fixture-secret-not-for-browser"
        self.assertEqual(_studio_diagnostic("metadata", PermissionError("unsafe_profile_owner")),
                         "metadata:unsafe_profile_owner")
        self.assertEqual(_studio_diagnostic("metadata", PermissionError(secret)),
                         "metadata:permission_denied")
        with patch.object(self.controller, "security", side_effect=PermissionError(secret)):
            status, response = self.request("enable", confirmed=True)
        self.assertEqual(status, 200)
        self.assertEqual(response["state"], "error")
        self.assertEqual(response["diagnostic"], "preflight:permission_denied")
        self.assertNotIn(secret, json.dumps(response))
        self.assertFalse(response["enabled"])
        self.assertFalse((self.folder / DISCOVERY_NAME).exists())

    def stale_fixture(self, origin=None):
        initial = self.enable()
        b = self.controller.bridge
        path = self.folder / DISCOVERY_NAME
        descriptor = json.loads(path.read_bytes())
        if origin is not None:
            descriptor["origin"] = origin
            path.write_text(json.dumps(descriptor), encoding="utf-8")
        # Simulate an abrupt process exit: no unpublish or DB mutation. A
        # separate fixture controller models the successor process.
        self.controller.bridge = None
        return initial, b, path, descriptor

    def test_corrupt_discovery_is_not_overwritten(self):
        _, _, path, _ = self.stale_fixture()
        path.write_bytes(b"unknown")
        before = self.factory_calls
        reopened = self.new_controller()
        reopened.restore()
        self.assertEqual(reopened.public()["error"], "discovery_conflict")
        self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_invalid")
        self.assertEqual(path.read_bytes(), b"unknown")
        self.assertEqual(self.factory_calls, before)

    def assert_recovered_http(self, controller):
        # The original HTTP handler captures the predecessor controller.
        # Rebind the fixture to the successor just as a new Client process
        # constructs its handler with its own StudioBridgeControl.
        self.assertIs(self.controller, controller)
        self.assertEqual(self.request("check"), (409, {"error": "bridge_disabled"}))
        self.server.RequestHandlerClass = web_client.make_handler(
            self.folder, lambda: self.port, "fixture-csrf", studio_bridge=controller)
        status, data = self.request("check")
        self.assertEqual(status, 200, data)
        self.assertEqual(data["state"], "verified")

    def test_same_port_recovery_requires_exclusive_profile_guard(self):
        initial, old, path, descriptor = self.stale_fixture()
        raw = path.read_bytes()
        blocked = self.new_controller(recovery_guard=False)
        blocked.restore()
        self.assertEqual(blocked.public()["diagnostic"], "recovery:recovery_guard_unavailable")
        self.assertEqual(path.read_bytes(), raw)
        recovered = self.new_controller()
        self.controller = recovered
        recovered.restore()
        self.assertTrue(recovered.public()["enabled"])
        self.assertEqual(recovered.bridge.bridge_id, initial["bridge_id"])
        self.assertEqual(recovered.bridge.principal, old.principal)
        self.assertEqual(recovered.bridge.permissions, old.permissions)
        self.assertEqual(recovered.bridge._token(), old._token())
        self.assertNotEqual(recovered.bridge.launch_id, descriptor["launch_identity"])
        self.assertEqual(json.loads(path.read_bytes())["origin"], descriptor["origin"])

    def test_unoccupied_old_port_recovers_without_generation(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            old_port = sock.getsockname()[1]
        initial, old, path, descriptor = self.stale_fixture("http://127.0.0.1:" + str(old_port))
        config = self.folder / "managers.json"
        config.write_bytes(b"unchanged")
        history = self.folder / "existing-history-fixture"
        history.write_bytes(b"saved history")
        identity_path = self.folder / IDENTITY_NAME
        grant = json.loads(identity_path.read_bytes())
        grant["permissions"] = ["read", "chat"]
        identity_path.write_text(json.dumps(grant), encoding="utf-8")
        identity = identity_path.read_bytes()
        token = (self.folder / TOKEN_NAME).read_bytes()
        opt_in = (self.folder / OPT_IN_NAME).read_bytes()
        reopened = self.new_controller()
        self.controller = reopened
        reopened.restore()
        self.assertTrue(reopened.public()["enabled"], reopened.public()["diagnostic"])
        self.assertEqual(reopened.bridge.bridge_id, initial["bridge_id"])
        self.assertEqual(reopened.bridge.permissions, ("read", "chat"))
        self.assertNotEqual(reopened.bridge.launch_id, old.launch_id)
        self.assertEqual(json.loads(path.read_bytes())["origin"], "http://127.0.0.1:" + str(self.port))
        self.assert_recovered_http(reopened)
        self.assertEqual((self.folder / IDENTITY_NAME).read_bytes(), identity)
        self.assertEqual((self.folder / TOKEN_NAME).read_bytes(), token)
        self.assertEqual((self.folder / OPT_IN_NAME).read_bytes(), opt_in)
        self.assertEqual(config.read_bytes(), b"unchanged")
        self.assertEqual(history.read_bytes(), b"saved history")

    def test_live_or_ambiguous_old_origin_is_never_replaced(self):
        from unittest.mock import patch
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen(8)
            _, _, path, _ = self.stale_fixture("http://127.0.0.1:" + str(listener.getsockname()[1]))
            raw = path.read_bytes()
            before = self.factory_calls
            reopened = self.new_controller()
            reopened.restore()
            self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_live_or_unknown")
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.factory_calls, before)
        with patch("bridge_runtime._windows_listener_pids",
                   side_effect=PermissionError("discovery_live_or_unknown")):
            reopened.restore()
            self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_live_or_unknown")
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.factory_calls, before)
        # A listener appearing between the two native observations must
        # block publication even if the initial observation was empty.
        with patch("bridge_runtime._windows_listener_pids", side_effect=[set(), {1234}]):
            reopened.restore()
            self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_live_or_unknown")
            self.assertEqual(path.read_bytes(), raw)
            self.assertEqual(self.factory_calls, before)

    def test_native_empty_inventory_does_not_contact_old_port(self):
        from unittest.mock import patch
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            old_port = sock.getsockname()[1]
        self.stale_fixture("http://127.0.0.1:" + str(old_port))
        reopened = self.new_controller()
        self.controller = reopened
        with patch("bridge_runtime._windows_listener_pids", return_value=set()) as inventory:
            with patch("bridge_runtime.socket.socket", side_effect=AssertionError("old origin contacted")):
                reopened.restore()
            self.assertEqual(inventory.call_count, 4)
        self.assertTrue(reopened.public()["enabled"], reopened.public()["diagnostic"])
        self.assert_recovered_http(reopened)

    def test_foreign_descriptor_and_acl_block_recovery(self):
        _, _, path, descriptor = self.stale_fixture()
        changed = {**descriptor, "bridge_id": "1" * 32}
        path.write_text(json.dumps(changed), encoding="utf-8")
        raw = path.read_bytes()
        reopened = self.new_controller()
        reopened.restore()
        self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_identity_mismatch")
        self.assertEqual(path.read_bytes(), raw)
        path.write_text(json.dumps(descriptor), encoding="utf-8")
        raw = path.read_bytes()
        self.reject_acl = True
        reopened.restore()
        self.assertFalse(reopened.public()["enabled"])
        self.assertEqual(path.read_bytes(), raw)

    def test_invalid_descriptor_fields_and_missing_credential_fail_closed(self):
        _, _, path, descriptor = self.stale_fixture()
        reopened = self.new_controller()
        before = self.factory_calls
        for change in ({"origin": "http://localhost:12345"}, {"origin": "http://127.0.0.1:99999"},
                       {"origin": "http://127.0.0.1:12345/path"}, {"protocol_version": "2.0.0"},
                       {"credential_ref": "../secret"}, {"launch_identity": "invalid"}):
            with self.subTest(change=change):
                raw = json.dumps({**descriptor, **change}).encode()
                path.write_bytes(raw)
                reopened.restore()
                self.assertEqual(reopened.public()["diagnostic"], "recovery:discovery_invalid")
                self.assertEqual(path.read_bytes(), raw)
        path.write_text(json.dumps(descriptor), encoding="utf-8")
        raw = path.read_bytes()
        (self.folder / TOKEN_NAME).unlink()
        reopened.restore()
        self.assertEqual(reopened.public()["diagnostic"], "recovery:credential_unavailable")
        self.assertEqual(path.read_bytes(), raw)
        self.assertFalse((self.folder / TOKEN_NAME).exists())
        self.assertEqual(self.factory_calls, before)

    def test_revoked_read_never_recreated_or_recovered(self):
        _, _, path, _ = self.stale_fixture()
        raw = path.read_bytes()
        identity_path = self.folder / IDENTITY_NAME
        identity = json.loads(identity_path.read_bytes())
        identity["permissions"] = []
        identity_path.write_text(json.dumps(identity), encoding="utf-8")
        before = self.factory_calls
        reopened = self.new_controller()
        reopened.restore()
        self.assertEqual(reopened.public()["diagnostic"], "preflight:read_permission_revoked")
        self.assertEqual(path.read_bytes(), raw)
        self.assertEqual(json.loads(identity_path.read_bytes()), identity)
        self.assertEqual(self.factory_calls, before)

    def test_disabled_preference_never_recovers_stale_record(self):
        _, _, path, _ = self.stale_fixture()
        raw = path.read_bytes()
        (self.folder / OPT_IN_NAME).write_text('{"enabled":false}', encoding="utf-8")
        reopened = self.new_controller()
        reopened.restore(legacy_opt_in=True)
        self.assertEqual(reopened.public()["state"], "disabled")
        self.assertEqual(path.read_bytes(), raw)

    def test_corrupt_opt_in_does_not_silently_activate(self):
        (self.folder / OPT_IN_NAME).write_bytes(b"invalid")
        self.controller.restore(legacy_opt_in=True)
        self.assertEqual(self.controller.public()["state"], "error")
        self.assertFalse(self.controller.public()["enabled"])
        self.assertEqual(self.request("enable", confirmed=True)[1]["state"], "error")
        self.assertEqual((self.folder / OPT_IN_NAME).read_bytes(), b"invalid")


if __name__ == "__main__":
    unittest.main()
