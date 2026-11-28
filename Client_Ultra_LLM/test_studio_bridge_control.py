"""Isolated real HTTP lifecycle tests; no production profile or Manager."""
from http.server import ThreadingHTTPServer
import http.client
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest

from bridge_runtime import ClientBridge, StudioBridgeControl, DISCOVERY_NAME, TOKEN_NAME, IDENTITY_NAME, OPT_IN_NAME, _studio_private
from test_client_bridge import PROFILES, snapshot
import web_client


class StudioBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name).resolve()
        self.folder.chmod(0o700)
        # Explicit fixture ACL injection for portable unit tests; physical ACL
        # is separately exercised by the source Chrome fixture on Windows.
        self.reject_acl = False
        self.offline = False
        self.factory_calls = 0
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
        return ClientBridge(folder, profiles=lambda: PROFILES, snapshot=get, initial_permissions=("read",))

    def new_controller(self):
        return StudioBridgeControl(self.folder, lambda: self.port, factory=self.factory, security=self.security)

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
        self.assertEqual(self.request("check")[1]["state"], "degraded")
        b = self.controller.bridge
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

    def test_stale_discovery_is_not_overwritten(self):
        (self.folder / DISCOVERY_NAME).write_bytes(b"unknown")
        self.assertEqual(self.request("enable", confirmed=True)[1]["error"], "discovery_conflict")
        self.assertEqual((self.folder / DISCOVERY_NAME).read_bytes(), b"unknown")
        self.assertEqual(self.factory_calls, 0)

    def test_corrupt_opt_in_does_not_silently_activate(self):
        (self.folder / OPT_IN_NAME).write_bytes(b"invalid")
        self.controller.restore(legacy_opt_in=True)
        self.assertEqual(self.controller.public()["state"], "error")
        self.assertFalse(self.controller.public()["enabled"])
        self.assertEqual(self.request("enable", confirmed=True)[1]["state"], "error")
        self.assertEqual((self.folder / OPT_IN_NAME).read_bytes(), b"invalid")


if __name__ == "__main__":
    unittest.main()
