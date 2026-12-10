"""Exercise the shipped original CLI with a fresh private test profile. No installed config."""
import hashlib, http.client, json, os, pathlib, socket, ssl, subprocess, sys, time
from pathlib import Path
dist,home,engine,models=map(Path,sys.argv[1:])
home.mkdir()
runtime=dist/'resources/python'
python=runtime/'python.exe'
core=runtime/'core'
root=home/'manager-core-v1'
def worker(req):
    r=subprocess.run([python,'-I','-B',core/'desktop_host.py',home,'worker'],input=json.dumps(dict(v=1,**req)).encode()+b'\n',
                     capture_output=True,check=True,timeout=60)
    return json.loads(r.stdout)
def free():
    with socket.socket() as s:
        s.bind(('127.0.0.1',0))
        return s.getsockname()[1]
port=free()
fields=dict(manager_id='standalone-qa',display_name='Standalone',colibri_root=str(engine),models_root=str(models),
            bind_host='127.0.0.1',listen_port=port,allowed_client_ips=[],slots=[dict(slot_id='qa',api_port=free(),protected=False)],
            tls_mode='auto',cert_file='',key_file='',renew=False,client_id='',client_digest='',doctor_model='',doctor_engine='')
s=worker(dict(op='save',revision='',instance='',fields=fields))
assert s['configured']
cmd=[python,'-I','-B',core/'live_manager.py','--config',root/'manager.json']
assert subprocess.run(cmd+['--check-config'],capture_output=True,timeout=12,check=True).stdout.strip()==b'MANAGER_CONFIGURATION_OK'
ctx=ssl.create_default_context(cafile=s['certificate'])
def get():
    conn=http.client.HTTPSConnection('127.0.0.1',port,context=ctx,timeout=6)
    try:
        conn.request('GET','/v1/snapshot',headers={'Authorization':'Bearer '+(root/'viewer.key').read_text('ascii')})
        r=conn.getresponse()
        assert r.status==200 and json.load(r)['manager_id']=='standalone-qa'
    finally:conn.close()
with subprocess.Popen(cmd,cwd=home,creationflags=subprocess.CREATE_NO_WINDOW,stdin=subprocess.DEVNULL,
                      stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as child:
    try:
        deadline=time.monotonic()+15
        while True:
            try:get();break
            except ConnectionRefusedError:
                if child.poll() is not None or time.monotonic()>deadline:raise
                time.sleep(.1)
        for op,code in [('start','address_or_port_busy'),('stop','wrong_state')]:
            assert worker(dict(op=op,revision=s['revision'],instance=''))['error']==code
        get()
        assert child.poll() is None
        print('PASS standalone --check-config, real authenticated snapshot twice, GUI refuses duplicate and foreign Stop')
    finally:
        # The plain CLI has no desktop stop event. Only this test's original process
        # handle is closed, after the two read-only requests, with no loaded models.
        if child.poll() is None:child.terminate()
        child.wait(timeout=10)
with socket.socket() as sock:
    sock.bind(('127.0.0.1',port))
print('PASS test-owned CLI process exited and port released')
