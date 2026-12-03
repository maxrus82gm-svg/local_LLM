"""Offline preflight tests, actual isolated files; no engine/model execution."""
import copy
import json
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import live_manager
import setup_preflight as preflight
from test_colibri2_runner import CLI_CONTRACT_SOURCE

HERE = Path(__file__).parent


class SetupPreflightTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.colibri = self.root / "Colibri source"
        self.models = self.root / "Models"
        (self.colibri / "c").mkdir(parents=True)
        self.models.mkdir()
        (self.colibri / "c" / "coli").write_text(CLI_CONTRACT_SOURCE, encoding="utf-8")
        (self.colibri / "c" / "version.py").write_text("__version__ = '2.1.0'", encoding="utf-8")
        (self.colibri / "c" / "openai_server.py").write_text("raise RuntimeError('must never execute')", encoding="utf-8")
        (self.colibri / "ULTRA-CONTROL.py").write_text("raise RuntimeError('must never execute')", encoding="utf-8")

    def candidate(self):
        return {"manager_id": "new-manager", "display_name": "New Manager",
                "colibri_root": str(self.colibri), "models_root": str(self.models),
                "cert_file": str(self.root / "private" / "cert.pem"),
                "key_file": str(self.root / "private" / "key.pem"),
                "bind_host": "127.0.0.1", "listen_port": 18443,
                "slots": [{"slot_id": "new-slot", "api_port": 18001, "protected": False}],
                "allowed_client_ips": ["127.0.0.1"],
                "clients": [{"client_id": "new-client", "sha256": "a" * 64,
                             "allowed_slots": ["new-slot"]}]}

    def call_cli(self, request=None, raw=None):
        data = raw if raw is not None else json.dumps(request).encode("utf-8")
        proc = subprocess.run([sys.executable, "-B", str(HERE / "setup_preflight.py")],
                              input=data, capture_output=True, timeout=20)
        self.assertEqual(proc.stderr, b"")
        return proc.returncode, json.loads(proc.stdout)

    def test_existing_runner_source_contract_and_no_execution(self):
        launcher = self.colibri / "c" / "coli"
        with launcher.open("a", encoding="utf-8") as stream:
            stream.write("\nraise RuntimeError('never execute selected source')\n")
        result = preflight.inspect_colibri(str(self.colibri))
        self.assertEqual(result, {"state": "source_contract_present",
                                  "expected_version": "2.1.0", "runtime_verified": False})

    def test_wrong_version_rejected(self):
        (self.colibri / "c" / "version.py").write_text("__version__ = '99.0.0'", encoding="utf-8")
        self.assertEqual(preflight.inspect_colibri(str(self.colibri))["reason"], "version_mismatch")

    def test_missing_cli_flag_and_stop_protocol_rejected(self):
        launcher = self.colibri / "c" / "coli"
        for source in (CLI_CONTRACT_SOURCE.replace("common.add_argument('--gpu')", ""),
                       CLI_CONTRACT_SOURCE.replace("def serve_stopfile(): pass", "")):
            launcher.write_text(source, encoding="utf-8")
            self.assertEqual(preflight.inspect_colibri(str(self.colibri))["reason"], "cli_contract_mismatch")

    def test_invalid_source_rejected_without_exception_text(self):
        (self.colibri / "c" / "coli").write_text("def secret_path(:", encoding="utf-8")
        result = preflight.inspect_colibri(str(self.colibri))
        self.assertEqual(result["reason"], "invalid_source")
        self.assertNotIn("secret_path", json.dumps(result))

    def test_missing_marker_rejected(self):
        (self.colibri / "ULTRA-CONTROL.py").unlink()
        self.assertEqual(preflight.inspect_colibri(str(self.colibri))["reason"], "layout_missing")

    def test_oversized_source_rejected_before_read(self):
        with (self.colibri / "c" / "coli").open("wb") as stream:
            stream.truncate(preflight.MAX_SOURCE_BYTES + 1)
        self.assertEqual(preflight.inspect_colibri(str(self.colibri))["reason"], "unsafe_source_file")

    def test_relative_and_traversal_paths_rejected(self):
        for value in ("relative", str(self.root) + "/../escape", None, "//server/share"):
            with self.subTest(value=value):
                self.assertEqual(preflight.inspect_colibri(value)["reason"], "invalid_local_path")

    def test_reparse_attribute_rejected_and_no_source_read(self):
        self.assertTrue(preflight.is_link(SimpleNamespace(st_mode=stat.S_IFDIR, st_file_attributes=0x400)))
        with patch.object(preflight, "is_link", return_value=True), \
             patch.object(preflight, "bounded_source", side_effect=AssertionError("unexpected read")):
            self.assertEqual(preflight.inspect_colibri(str(self.colibri))["reason"], "linked_path")

    def test_empty_model_directory_is_observation_not_compatibility(self):
        result = preflight.inspect_models(str(self.models))
        self.assertEqual(result, {"state": "inventory_observed", "directories": 0,
                                  "with_metadata_markers": 0, "linked_entries_skipped": 0,
                                  "complete": True, "model_compatibility_verified": False})

    def test_model_markers_count_without_opening_weights_or_metadata(self):
        a = self.models / "A"
        b = self.models / "B" / "model.colibri"
        c = self.models / "C" / "deep" / "nested"
        a.mkdir()
        b.mkdir(parents=True)
        c.mkdir(parents=True)
        (a / "weights.gguf").touch()
        (b / "config.json").write_text("not parsed", encoding="utf-8")
        (c / "not-immediate.gguf").touch()
        (self.models / "loose.gguf").touch()
        with patch.object(Path, "open", side_effect=AssertionError("model content read")):
            result = preflight.inspect_models(str(self.models))
        self.assertEqual(result["directories"], 3)
        self.assertEqual(result["with_metadata_markers"], 2)
        self.assertTrue(result["complete"])
        self.assertFalse(result["model_compatibility_verified"])

    def test_model_inventory_bounded_by_directory_count(self):
        for i in range(4):
            (self.models / str(i)).mkdir()
        with patch.object(preflight, "MAX_MODEL_DIRS", 2):
            result = preflight.inspect_models(str(self.models))
        self.assertEqual(result["directories"], 2)
        self.assertFalse(result["complete"])

    def test_model_inventory_bounded_by_entry_budget(self):
        model = self.models / "A"
        model.mkdir()
        for i in range(8):
            (model / str(i)).touch()
        with patch.object(preflight, "MAX_ENTRIES", 3):
            result = preflight.inspect_models(str(self.models))
        self.assertFalse(result["complete"])

    def test_in_memory_config_uses_canonical_loader_rules_without_write(self):
        raw = self.candidate()
        before = copy.deepcopy(raw)
        with patch.object(live_manager, "_read_json", side_effect=AssertionError("profile access")):
            result = preflight.prepare_candidate(raw)
        self.assertEqual(raw, before)
        self.assertEqual(result["control"], {"owner_go": False})
        self.assertFalse(result["clients"][0]["control_models"])
        self.assertFalse(result["clients"][0]["pairing_admin"])
        self.assertFalse((self.root / "private").exists())
        # Existing file-based loader and new in-memory path must agree exactly.
        path = self.root / "fixture.json"
        path.write_text(json.dumps(result), encoding="utf-8")
        self.assertEqual(live_manager.load_config(path), result)

    def test_control_vpn_unknown_field_and_plaintext_token_denied(self):
        for field, value in (("control", {"owner_go": True}), ("vpn_listener", {}),
                             ("unknown", "value")):
            raw = self.candidate()
            raw[field] = value
            with self.assertRaisesRegex(preflight.Rejected, "invalid_candidate_fields"):
                preflight.prepare_candidate(raw)
        raw = self.candidate()
        raw["clients"][0]["token"] = "private-token"
        with self.assertRaisesRegex(preflight.Rejected, "invalid_client_fields"):
            preflight.prepare_candidate(raw)

    def test_config_uses_explicit_slots_and_canonical_acl_port_rules(self):
        for change in (
                {"slots": []},
                {"slots": [{"slot_id": "new-slot", "api_port": 18443, "protected": False}]},
                {"bind_host": "0.0.0.0"},
                {"allowed_client_ips": ["8.8.8.8"]},
                {"clients": [{"client_id": "new-client", "sha256": "a"*64, "allowed_slots": ["absent"]}]},
                {"clients": [{"client_id": "new-client", "sha256": "bad", "allowed_slots": ["new-slot"]}]}):
            raw = self.candidate()
            raw.update(change)
            with self.subTest(change=change), self.assertRaises(preflight.Rejected):
                preflight.prepare_candidate(raw)

    def test_same_tls_path_and_duplicate_grants_rejected(self):
        raw = self.candidate()
        raw["key_file"] = raw["cert_file"]
        with self.assertRaisesRegex(preflight.Rejected, "tls_paths_must_differ"):
            preflight.prepare_candidate(raw)
        raw = self.candidate()
        raw["clients"][0]["allowed_slots"] *= 2
        with self.assertRaisesRegex(preflight.Rejected, "invalid_client_access"):
            preflight.prepare_candidate(raw)

    def test_cli_inspect_protocol_returns_no_paths_or_activation(self):
        code, result = self.call_cli({"schema_version": 1, "operation": "inspect_roots",
                                     "colibri_root": str(self.colibri), "models_root": str(self.models)})
        self.assertEqual(code, 0)
        self.assertEqual(result["colibri"]["state"], "source_contract_present")
        self.assertEqual(result["activation"], "not_authorized")
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_cli_config_protocol_does_not_echo_digest_paths_or_claim_tls(self):
        code, result = self.call_cli({"schema_version": 1, "operation": "validate_candidate",
                                     "candidate": self.candidate()})
        self.assertEqual(code, 0)
        self.assertEqual(result["state"], "schema_valid")
        self.assertFalse(result["tls_verified"])
        self.assertFalse(result["port_availability_verified"])
        self.assertEqual(result["activation"], "not_authorized")
        self.assertNotIn("a" * 64, json.dumps(result))
        self.assertNotIn(str(self.root), json.dumps(result))

    def test_cli_rejects_bad_schema_unknown_keys_duplicate_json_oversize(self):
        for data in (b'{"schema_version":true,"operation":"inspect_roots"}',
                     b'{"schema_version":1,"schema_version":1}',
                     b'{"schema_version":1,"operation":"validate_candidate","candidate":{},"token":"secret"}',
                     b'x' * (preflight.MAX_REQUEST_BYTES + 1)):
            with self.subTest(size=len(data)):
                code, result = self.call_cli(raw=data)
                self.assertEqual(code, 2)
                self.assertEqual(result["state"], "rejected")
                self.assertEqual(result["activation"], "not_authorized")
                self.assertNotIn("secret", json.dumps(result))


if __name__ == "__main__":
    unittest.main()
