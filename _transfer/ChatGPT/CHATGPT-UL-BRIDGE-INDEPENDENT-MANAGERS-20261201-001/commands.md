# AUTHOR OFFLINE E187
Exact base ac329e6e768558edaefd8b06f475fe7f1e6cc860, isolated git archive under Test/<TASK-ID>, four edited files read as exact git blobs before edits. Windows HOME Python 3.12 existing Studio venv, per-job isolated TEMP/TMP/LOCALAPPDATA; no production profile or inference.
- RED B2: python -B -m unittest -v test_client_bridge.BridgeTests.test_partial_catalog_and_health_do_not_wait_for_slow_manager on old runtime, exit1 expected assertion.
- RED B3: python -B -m unittest -v test_studio_bridge_control.StudioBridgeTests.test_startup_discovery_waits_for_http_loop on old runtime, exit1 expected assertion.
- Client final: python -B -m unittest -v test_client_bridge test_studio_bridge_control test_streaming test_web_client (81/81 exit0).
- Manager final: python -B -m unittest -v test_live_manager test_chat_runtime test_streaming (37/37 exit0).
- Contract: python -B Contracts/ClientBridge/v1/fixtures/check_fixtures.py (68 shape/sequence checks exit0).
- Compat: python -B compat_probe.py (exact Studio #720 transport 54ca349a5fbd79848fcabb05aa00b15e0eb164d6, protected discovery injected, actual loopback HTTP and synthetic engine, exit0).
- Browser: node test_browser_studio_bridge.mjs (headless Chrome, isolated source Client/TLS synthetic Manager, exit0).
First candidate 39 PASS/4 FAIL/1 ERROR; cold stagger publication and intended OFFLINE row omission corrected. Intermediate 49/49; edge tests 3/3. First compat assertion checked prepare rather than actual pre-dispatch guard; fixed harness only. Final exact source pins in manifest. Hosted CI and independent/OWNER/live NOT RUN at author submission.
