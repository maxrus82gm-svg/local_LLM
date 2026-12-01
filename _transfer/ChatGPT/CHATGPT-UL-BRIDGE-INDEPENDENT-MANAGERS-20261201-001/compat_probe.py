
import os,sys,uuid,threading,types,time,http.client,json
from pathlib import Path
from http.server import ThreadingHTTPServer
stage=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(stage/"offline"/"Client_Ultra_LLM"))
import test_client_bridge as qa
import web_client
import colibri_bridge_transport as studio
from chat_client import ChatClientError
case=qa.BridgeTests("test_catalog_local_claim_busy_before_dispatch_and_revision_recovers")
case.setUp()
bridge=case.bridge
posts=[]
holder={}
base=web_client.make_handler(case.folder,lambda:holder["port"],"qa-csrf",bridge=bridge)
class Counted(base):
    def do_POST(self):
        posts.append(self.path)
        return super().do_POST()
server=ThreadingHTTPServer(("127.0.0.1",0),Counted)
holder["port"]=server.server_address[1]
server.daemon_threads=True
thread=threading.Thread(target=server.serve_forever,daemon=True)
thread.start()
g=None
try:
    # Exercise the EXACT Studio consumer's real schema, catalog, prepare/run
    # and HTTP; only protected discovery is injected for this synthetic profile.
    d=types.SimpleNamespace(origin="http://127.0.0.1:"+str(holder["port"]),
                            launch_identity=bridge.launch_id,token=bridge._token())
    transport=object.__new__(studio.StandardColibriTransport)
    transport.profile=case.folder
    transport.expected=bridge.bridge_id
    transport._descriptor=d
    transport._fresh=lambda:d
    transport.contract=studio.Contract()
    transport.idle_timeout=10
    t=case.t
    def prepare():
        return transport.prepare(request_id=uuid.uuid4().hex,target_id=t["target_id"],
            messages=qa.USER,conversation_id=uuid.uuid4().hex,turn_id=uuid.uuid4().hex,
            enabled_targets={t["target_id"]},expected_instance_id=t["instance_id"])
    f=prepare()
    g=bridge.start(case.request())
    catalog=transport.catalog()
    row=next(x for x in catalog["targets"] if x["target_id"]==t["target_id"])
    assert row["status"]=="BUSY" and row["allowed_operations"]==[]
    assert catalog["catalog_revision"]==transport._health()["catalog_revision"]
    try: transport.run(f)
    except studio.BridgeFault as e: assert e.code=="stale_target",e.code
    else: raise AssertionError("known BUSY did not refuse dispatch")
    assert posts==[] and case.calls==[]
    print("STUDIO KNOWN BUSY: 0 physical POST, 0 synthetic upstream calls")
    assert list(g)[-1]["state"]=="SUCCEEDED"
    g=None
    assert len(case.calls)==1
    result=transport.run(f)
    assert result.state=="SUCCEEDED" and result.complete,(result.state,result.error_code)
    assert len(posts)==1 and len(case.calls)==2
    print("STUDIO READY: 1 physical POST, 1 additional synthetic upstream, validated SSE")
    f2=prepare()
    attempts=[]
    def reject(*args,**kwargs):
        attempts.append(1)
        raise ChatClientError("slot_chat_in_progress",409)
        yield
    bridge._stream=reject
    result=transport.run(f2)
    assert result.error_code=="slot_busy" and not result.complete,(result.state,result.error_code)
    assert result.remote_state is not None and result.remote_state["state"]=="FAILED",result.remote_state
    assert len(posts)==2 and len(attempts)==1 and len(case.calls)==2
    print("STUDIO LATE RACE: 1 physical POST, 1 Manager rejection, slot_busy, FAILED journal, 0 retry")
    bridge._stream=case.fake_stream
    old_snapshot=bridge._snapshot
    def down(p):
        if p["manager_id"]=="m2":
            raise ChatClientError("manager_connection_failed",503)
        return old_snapshot(p)
    bridge._snapshot=down
    bridge.refresh()
    assert bridge.health()["status"]=="DEGRADED"
    held,release=threading.Event(),threading.Event()
    def slow(p):
        if p["manager_id"]=="m2":
            held.set()
            if not release.wait(10):
                raise AssertionError("fixture barrier expired")
            raise ChatClientError("manager_connection_failed",503)
        return old_snapshot(p)
    bridge._snapshot=slow
    ro=object.__new__(studio.ReadOnlyColibriTransport)
    ro.profile=case.folder;ro.expected=bridge.bridge_id;ro._descriptor=d
    ro._fresh=lambda:d;ro.contract=studio.Contract()
    try:
        started=time.monotonic()
        cat=ro.catalog()
        elapsed=time.monotonic()-started
        assert held.is_set() and not release.is_set()
        assert elapsed<3,elapsed
        assert {x["manager_id"] for x in cat["targets"]}=={"m1"}
        health_started=time.monotonic()
        assert ro._health()["status"]=="DEGRADED"
        health_elapsed=time.monotonic()-health_started
        assert health_elapsed<0.5,health_elapsed
        assert len(posts)==2 and len(case.calls)==2
        print("READ_ONLY PARTIAL: exact Studio transport %.3fs, health %.3fs, 1 visible Manager, DEGRADED, 0 POST"%(elapsed,health_elapsed))
        try:
            transport.run(prepare())
        except studio.BridgeFault as exc:
            assert exc.code=="chat_permission_required",exc.code
            print("LEGACY STANDARD DEGRADED GATE:",exc.code,"0 POST")
        else:
            raise AssertionError("pinned Standard unexpectedly accepted degraded")
        # No Studio changes: verify the producer's v1 endpoint actually admits
        # the healthy target with a synthetic engine, while peer remains blocked.
        req=case.request()
        c=http.client.HTTPConnection("127.0.0.1",holder["port"],timeout=3)
        try:
            c.request("POST","/bridge/v1/chat/stream",json.dumps(req),{
                "Authorization":"Bearer "+bridge._token(),"Content-Type":"application/json"})
            res=c.getresponse()
            body=res.read().decode()
            assert res.status==200,res.status
            events=[json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]
            assert events[-1]["state"]=="SUCCEEDED",events[-1]["state"]
        finally:
            c.close()
        assert not release.is_set()
        assert len(posts)==3 and len(case.calls)==3
        print("DIRECT v1 DEGRADED: 1 physical POST / 1 synthetic upstream on healthy Manager, peer blocked")
    finally:
        release.set()
    print("COMPAT_PASS")
finally:
    if g is not None:
        g.close()
    server.shutdown();server.server_close();thread.join(3);case.doCleanups()
