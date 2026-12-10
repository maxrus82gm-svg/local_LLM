"""MGUI-02b: real Manager GET handler / TLS / Desktop transport / Client.
Only loopback, ephemeral certificates and injected hardware/control fixtures.
Never read installed profiles, start models or instantiate real ModelControl.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

def require(condition, label):
    if not condition:
        raise AssertionError(label)

def certificate(root, name, ip, openssl):
    key, cert, cnf = (root / (name + suffix) for suffix in (".key", ".pem", ".cnf"))
    cnf.write_text(
        "[req]\nprompt=no\ndistinguished_name=dn\nx509_extensions=ext\n"
        "[dn]\nCN=synthetic-manager\n[ext]\n"
        "subjectAltName=IP:" + ip + "\n"
        "basicConstraints=critical,CA:TRUE\n"
        "keyUsage=critical,digitalSignature,keyEncipherment,keyCertSign\n"
        "extendedKeyUsage=serverAuth\n", encoding="ascii")
    subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                    "-sha256", "-days", "1", "-config", str(cnf),
                    "-keyout", str(key), "-out", str(cert)],
                   check=True, capture_output=True, timeout=25)
    return cert, key

def run(repo, scratch, evidence, openssl):
    sys.path[:0] = [str(repo / "Manager_Ultra_LLM"), str(repo / "Client_Ultra_LLM")]
    import live_manager as live
    import live_client as client
    from http.server import BaseHTTPRequestHandler
    instance = "b" * 32
    gui_token, client_token = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    def grant(name, token):
        return {"client_id":name,"sha256":hashlib.sha256(token.encode()).hexdigest(),
                "allowed_slots":["slot2"],"control_models":False}
    gui_grant, client_grant = grant("desktop-fixture", gui_token), grant("client-fixture", client_token)
    results = []
    def check(name, condition):
        require(condition, name)
        results.append({"id":name,"status":"PASS"})
        print("PASS",name,flush=True)
    state = {"mode":"normal","paths":[]}
    with tempfile.TemporaryDirectory(prefix="snapshot196-",dir=scratch) as temporary:
        root=Path(temporary)
        cert,key=certificate(root,"server","127.0.0.1",openssl)
        wrong_cert,_=certificate(root,"wrong","127.0.0.1",openssl)
        san_cert,san_key=certificate(root,"wrong-san","127.0.0.2",openssl)
        cfg={"manager_id":"synthetic-manager","display_name":"Synthetic Manager",
             "bind_host":"127.0.0.1","listen_port":8443,
             "cert_file":str(cert),"key_file":str(key),"colibri_root":str(root),
             "models_root":str(root),"allowed_client_ips":["127.0.0.1"],
             "clients":[gui_grant,client_grant],"control":{},
             "slots":[{"slot_id":"slot2","api_port":18001,"protected":False},
                      {"slot_id":"slot3","api_port":18002,"protected":False}]}
        class Controller:
            def runtime_config(self,current):return current
            def chat_binding(self,slot):return instance if slot=="slot2" else None
            def catalog(self,principal):
                allowed=principal["allowed_slots"]
                return {"manager_id":cfg["manager_id"],
                        "slots":[{"slot_id":s["slot_id"],"authorized":s["slot_id"] in allowed} for s in cfg["slots"]],
                        "instances":[{"slot_id":"slot2","instance_id":instance,"released":False,
                                      "model_id":"synthetic-model","mode":"cuda","state":"READY"}] if "slot2" in allowed else [],
                        "gpu":{"age_seconds":0,"devices":[{"uuid":"GPU-1","name":"Synthetic GPU","total_gib":16,"used_gib":4}]} if allowed else None}
        def engine(port,route):
            if route=="/health":
                return {"status":"ok","context_tokens":65536,
                        "scheduler":{"active":1,"queued":0,"capacity":1}}
            return {"data":[{"id":"synthetic-model" if port==18001 else "PRIVATE-DENIED"}]}
        def listener(port):
            return (17 if port==18001 else 18,"legacy-"+"a"*32)
        memory={"total_gib":64,"free_gib":40,"listeners":[{"port":18001,"pid":17},{"port":18002,"pid":18}]}
        with patch.object(live,"load_config",return_value=cfg), \
             patch.object(live,"_inventory_models",return_value=[]), \
             patch.object(live,"_os_telemetry",return_value=memory), \
             patch.object(live,"_local_api_json",side_effect=engine), \
             patch.object(live,"_chat_listener",side_effect=listener):
            real_handler=live.make_handler(root/"manager.json",cfg,object(),controller=Controller())
            class Handler(real_handler):
                def log_message(self,*_):pass
                def do_GET(self):
                    state["paths"].append(self.path)
                    mode=state["mode"]
                    if mode=="normal":return super().do_GET()
                    if mode=="redirect":
                        self.send_response(302)
                        self.send_header("Location","/must-not-follow")
                        self.send_header("Content-Length","0")
                        self.end_headers();return
                    if mode=="slow":time.sleep(0.7)
                    body={"malformed":b"{","invalid_utf8":b'{"x":"\xff"}',
                          "oversize":b"x"*(256*1024+1),"truncated":b"{",
                          "slow":b"{}"}.get(mode,b"{}")
                    try:
                        self.send_response(200)
                        self.send_header("Content-Type","text/plain" if mode=="wrong_type" else "application/json")
                        if mode!="oversize":
                            self.send_header("Content-Length",str(100 if mode=="truncated" else len(body)))
                        self.end_headers()
                        self.wfile.write(body)
                    except OSError:pass
            servers=[]
            def start(c,k):
                server=live.ShortTimeoutManagerHTTPServer(("127.0.0.1",0),Handler)
                server.daemon_threads=True
                context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version=ssl.TLSVersion.TLSv1_2
                context.load_cert_chain(c,k)
                server.socket=context.wrap_socket(server.socket,server_side=True)
                worker=threading.Thread(target=server.serve_forever,kwargs={"poll_interval":0.05},daemon=True)
                worker.start()
                servers.append((server,worker))
                return "https://127.0.0.1:"+str(server.server_address[1])
            try:
                endpoint=start(cert,key)
                profile={"endpoint":endpoint,"manager_id":cfg["manager_id"],"client_id":"desktop-fixture",
                         "ca":cert.read_text(encoding="ascii"),"token":gui_token}
                def probe(overrides=None,timeout=None):
                    payload={"profile":{**profile,**(overrides or {})}}
                    if timeout is not None:payload["timeoutMs"]=timeout
                    completed=subprocess.run(["node",str(Path(__file__).with_name("snapshot-probe.cjs"))],
                        input=json.dumps(payload),encoding="utf-8",capture_output=True,timeout=20,
                        env={**os.environ,"HTTPS_PROXY":"http://127.0.0.1:1","https_proxy":"http://127.0.0.1:1"})
                    require(completed.returncode==0,"Node probe infrastructure")
                    return json.loads(completed.stdout)
                first=probe()
                check("DESKTOP-REAL-HANDLER",first.get("ok") is True)
                projected=first["projection"]
                check("AUTHORIZED-EXACT-SLOT",projected["slots"]==[{"slot":"slot2","instance":instance,
                    "model":"synthetic-model","mode":"CUDA","state":"BUSY","context":65536,
                    "port":18001,"reported":["synthetic-model"],
                    "scheduler":{"active":1,"queued":0,"capacity":1}}])
                check("GPU-RAM-PROJECTION",projected["gpu"]["total"]==16 and projected["gpu"]["used"]==4
                      and projected["ram"]=={"total":64,"free":40})
                token_path=root/"client.token"
                token_path.write_text(client_token,encoding="ascii")
                ordinary=client.fetch_one({"endpoint":endpoint,"manager_id":cfg["manager_id"],
                    "client_id":"client-fixture","display_name":"Synthetic Manager","ca_cert":cert,"token_file":token_path})
                check("CLIENT-SAME-AUTHORITATIVE-STATE",ordinary["status"]=="online" and
                    ordinary["data"]["slots"][0]["instance_id"]==projected["slots"][0]["instance"] and
                    ordinary["data"]["slots"][0]["availability"]=="busy" and
                    ordinary["data"]["slots"][0]["context_tokens"]==65536 and
                    ordinary["data"]["slots"][1]["models"]==[])
                check("BAD-TOKEN",probe({"token":secrets.token_urlsafe(32)})=={"ok":False,"error":"unauthorized"})
                check("WRONG-MANAGER",probe({"manager_id":"different"})=={"ok":False,"error":"identity_or_contract"})
                check("WRONG-VIEWER",probe({"client_id":"different"})=={"ok":False,"error":"identity_or_contract"})
                check("WRONG-CA",probe({"ca":wrong_cert.read_text(encoding="ascii")})=={"ok":False,"error":"tls"})
                wrong_endpoint=start(san_cert,san_key)
                check("WRONG-TLS-SAN",probe({"endpoint":wrong_endpoint,"ca":san_cert.read_text(encoding="ascii")})=={"ok":False,"error":"tls"})
                before=len(state["paths"])
                for invalid in ("http://127.0.0.1:8443","https://192.168.0.1:8443","https://127.0.0.1:8443/other","https://localhost:8443"):
                    require(probe({"endpoint":invalid})=={"ok":False,"error":"invalid_profile"},"non-loopback profile")
                check("PROFILE-REJECTION-NO-REQUEST",len(state["paths"])==before)
                gui_grant["allowed_slots"]=[]
                revoked=probe()
                check("GRANT-RELOAD-REDACTION",revoked.get("ok") is True and revoked["projection"]["slots"]==[]
                    and revoked["projection"]["gpu"] is None)
                gui_grant["allowed_slots"]=["slot2"]
                cfg["allowed_client_ips"]=["127.0.0.2"]
                check("SOURCE-ALLOWLIST",probe()=={"ok":False,"error":"denied"})
                cfg["allowed_client_ips"]=["127.0.0.1"]
                before=len(state["paths"])
                state["mode"]="redirect"
                check("REDIRECT-NOT-FOLLOWED",probe()=={"ok":False,"error":"http_status"} and
                    state["paths"][before:]==["/v1/snapshot"])
                for mode,code in (("oversize","body_limit"),("malformed","bad_payload"),
                                  ("invalid_utf8","bad_payload"),("wrong_type","bad_payload"),
                                  ("truncated","transport")):
                    state["mode"]=mode
                    check("REJECT-"+mode.upper(),probe()=={"ok":False,"error":code})
                state["mode"]="slow"
                check("WALL-DEADLINE",probe(timeout=150)=={"ok":False,"error":"timeout"})
                state["mode"]="normal"
                check("RECOVERY-NEXT-SAMPLE",probe().get("ok") is True)
            finally:
                for server,worker in reversed(servers):
                    server.shutdown();server.server_close();worker.join(2)
                    require(not worker.is_alive(),"fixture server did not exit")
    check("EPHEMERAL-TEST-DIRECTORY-REMOVED",not root.exists())
    payload={"status":"PASS","scope":"synthetic loopback; real GET handler, mocked hardware/control; no installed runtime",
             "cases":results,"count":len(results)}
    if evidence:evidence.write_text(json.dumps(payload,indent=2)+"\n",encoding="utf-8")
    print("SYNTHETIC_CONTRACT_PASS",len(results),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--repo",type=Path,required=True)
    parser.add_argument("--scratch",type=Path,required=True)
    parser.add_argument("--evidence",type=Path)
    parser.add_argument("--openssl",default=shutil.which("openssl"))
    args=parser.parse_args()
    repo=args.repo.resolve(strict=True)
    scratch=args.scratch.resolve(strict=True)
    # CI uses Test/mgui. Owner tasks keep all scratch under their own Test/<TASK-ID>.
    require(scratch.is_dir() and (repo/"Test") in scratch.parents,"scratch scope")
    if args.evidence:
        args.evidence=args.evidence.resolve()
        require(args.evidence.is_relative_to(scratch),"evidence scope")
    require(bool(args.openssl),"OpenSSL fixture dependency missing")
    run(repo,scratch,args.evidence,args.openssl)
