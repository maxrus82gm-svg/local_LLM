"""HOME integration. Run with the packaged Python, a fresh directory and trusted engine inputs."""
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import time
import urllib.request

from desktop_host import dispatch
from desktop_tls import issue
from private_profile import Profile
from windows_process import NativeWindows
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/'Client_Ultra_LLM'))
from live_client import fetch_all, fetch_one


def port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        return sock.getsockname()[1]


def act(profile, op):
    state=dispatch(profile,dict(v=1,op='read'))
    return dispatch(profile,dict(v=1,op=op,revision=state['revision'],instance=state['instance']))


def packaged_client(out, executable, clients):
    from web_client import ensure_private_dir
    from live_client import load_profiles
    folder = ensure_private_dir(out/'client-private')
    config = [dict(p, ca_cert=str(p['ca_cert']), token_file=str(p['token_file'])) for p in clients]
    settings = folder/'managers.json'
    settings.write_text(json.dumps({'managers':config}),encoding='utf-8')
    assert len(load_profiles(settings)) == 2
    process = subprocess.Popen([executable,'--config-dir',str(folder),'--no-browser'],cwd=out)
    address = None
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        until = time.monotonic()+35
        port_file = folder/'.web-client.port'
        while not port_file.exists():
            if process.poll() is not None or time.monotonic()>until:
                raise RuntimeError('packaged Client did not publish its test port')
            time.sleep(.1)
        address = 'http://127.0.0.1:'+port_file.read_text(encoding='ascii').strip()
        with opener.open(address+'/api/status',timeout=15) as response:
            rows = json.load(response)['managers']
        assert len(rows)==2 and all(r['data']['telemetry']['manager_id']==r['manager_id'] for r in rows)
        script = Path(__file__).resolve().parents[3]/'Client_Ultra_LLM/test_browser_manager_telemetry.mjs'
        subprocess.run(['node',str(script),address,str(out/'chrome')],check=True,timeout=85)
    finally:
        try:
            if address and process.poll() is None:
                with opener.open(address+'/api/session',timeout=5) as response:
                    csrf = json.load(response)['csrf']
                request = urllib.request.Request(address+'/api/shutdown',data=b'{}',headers={
                    'Content-Type':'application/json','Origin':address,'X-Ultra-CSRF':csrf})
                with opener.open(request,timeout=5) as response:
                    assert response.status == 200
                assert process.wait(12)==0
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(8)


def main():
    out, engine, models, model, binary, python = map(lambda v:Path(v).resolve(),sys.argv[1:7])
    out.mkdir()
    apiport=port()
    native=NativeWindows()
    job = handle = None
    profiles, clients = [], []
    def log(event,**values):
        with (out/'measurements.jsonl').open('a',encoding='utf8') as stream:
            print(json.dumps(dict(event=event,**values)),file=stream)
        print(event,flush=True)
    try:
        for i in range(2):
            parent=out/str(i)
            parent.mkdir()
            p=Profile(parent)
            cert,key=issue(p,'127.0.0.1')
            token=secrets.token_urlsafe(40)
            token_file=p.write('test-reader.key',token.encode())
            listen=port()
            conf=dict(manager_id='instrument-'+str(i),display_name='Telemetry test '+str(i),
                bind_host='127.0.0.1',listen_port=listen,allowed_client_ips=['127.0.0.1'],
                colibri_root=str(engine),models_root=str(models),cert_file=cert,key_file=key,
                desktop=dict(version=1,tls_mode='auto'),control=dict(owner_go=False),
                slots=[dict(slot_id='s1',api_port=apiport if i==0 else port(),protected=False)],
                clients=[dict(client_id='instrument',sha256=hashlib.sha256(token.encode()).hexdigest(),
                              allowed_slots=['s1'],snapshot_only=False)])
            if i==0:
                observer_key=secrets.token_urlsafe(40)
                observer_file=p.write('test-observer.key',observer_key.encode())
                conf['clients'].append(dict(client_id='instrument-observer',
                    sha256=hashlib.sha256(observer_key.encode()).hexdigest(),
                    allowed_slots=['s1'],snapshot_only=True))
            p.write('manager.json',conf)
            profiles.append(p)
            assert act(p,'start')['state']=='running'
            clients.append(dict(manager_id=conf['manager_id'],display_name=conf['display_name'],
                endpoint=f'https://127.0.0.1:{listen}',ca_cert=cert,token_file=token_file,client_id='instrument'))
        samples=[]
        for _ in range(4):
            rows=fetch_all(clients)
            assert all(r['status']=='online' for r in rows),[r['error'] for r in rows]
            ts=[r['data']['telemetry'] for r in rows]
            assert [v['manager_id'] for v in ts]==['instrument-0','instrument-1']
            assert all(v['engine']['slots'][0]['slot_id']=='s1' for v in ts)
            samples.append(ts)
            time.sleep(3)
        latest=samples[-1][0]
        assert latest['cpu']['value']['physical_cores']>0 and latest['cpu']['value']['utilization_pct'] is not None
        log('multi-manager',manager_count=2,cpu=latest['cpu']['value'],ram=latest['ram'],
            gpu=[{k:v for k,v in g.items() if k!='device_id'} for g in latest['gpu']['value']],
            sample_times=[pair[0]['cpu']['sampled_at'] for pair in samples])
        winps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        reference=json.loads(subprocess.check_output([winps,'-NoProfile','-NonInteractive','-Command',
            "$p=Get-CimInstance Win32_Processor;$o=Get-CimInstance Win32_OperatingSystem;"
            "@{cores=($p|Measure-Object NumberOfCores -Sum).Sum;threads=($p|Measure-Object NumberOfLogicalProcessors -Sum).Sum;"
            "ram_gib=$o.TotalVisibleMemorySize/1MB;available_gib=$o.FreePhysicalMemory/1MB;load_pct=$p.LoadPercentage}|ConvertTo-Json -Compress"],
            creationflags=subprocess.CREATE_NO_WINDOW))
        assert reference['cores']==latest['cpu']['value']['physical_cores']
        assert reference['threads']==latest['cpu']['value']['logical_threads']
        assert abs(reference['ram_gib']-latest['ram']['total_gib'])<.02
        smi=Path(os.environ['SystemRoot'])/'System32/nvidia-smi.exe'
        if smi.is_file():
            lines=subprocess.check_output([smi,'--query-gpu=uuid,memory.total,memory.used,utilization.gpu,temperature.gpu',
                '--format=csv,noheader,nounits'],text=True,creationflags=subprocess.CREATE_NO_WINDOW).splitlines()
            cards={g['device_id']:g for g in latest['gpu']['value']}
            observed=[]
            for line in lines:
                uid,total,used,load,temp=map(str.strip,line.split(','))
                card=cards[uid]
                assert abs(float(total)-card['vram_total_bytes']/2**20)<2
                observed.append(dict(total_mib=float(total),used_mib=float(used),load_pct=float(load),temp_c=float(temp)))
            reference['nvidia_smi']=observed
        log('system-reference',**reference)
        fast=fetch_one(clients[0],hardware_only=True)
        assert fast['status']=='online' and fast['data']['scope']=='hardware_only' and fast['data']['slots']==[]
        assert fast['data']['telemetry']['gpu']['state']=='live'
        p=profiles[1]
        cfg=p.json('manager.json')
        saved=cfg['clients'][0]['allowed_slots']
        cfg['clients'][0]['allowed_slots']=[]
        p.write('manager.json',cfg)
        for only in (False,True):
            restricted=fetch_one(clients[1],hardware_only=only)
            assert restricted['status']=='online' and restricted['data']['telemetry']['gpu'] is None
            assert restricted['data']['telemetry']['engine']['slots']==[]
        cfg['clients'][0]['allowed_slots']=saved
        p.write('manager.json',cfg)
        log('fast-read-and-revocation')
        if '--client-exe' in sys.argv:
            packaged_client(out,sys.argv[sys.argv.index('--client-exe')+1],clients)
            log('packaged-client-chrome',managers=2)
        act(profiles[1],'stop')
        offline=fetch_all(clients)
        assert [r['status'] for r in offline]==['online','unreachable'] and offline[1]['data'] is None
        act(profiles[1],'start')
        assert fetch_one(clients[1])['status']=='online'
        log('disconnect-recovery')
        if '--generate' not in sys.argv:return
        # The engine writes only in the trial home. Its prepared metadata is a private copy.
        # The linked GGUF weights are opened by the existing engine in read-only mode.
        trial=out/'engine'
        trial.mkdir()
        metadata=trial/'model.colibri'
        shutil.copytree(model,metadata)
        env=dict(os.environ)
        for k in ('TEMP','TMP','TMPDIR','APPDATA','LOCALAPPDATA','USERPROFILE','HOME','HF_HOME','COLI_SETUP_HOME','XDG_CACHE_HOME'):
            target=trial/k
            target.mkdir()
            env[k]=str(target)
        env.update(COLI_ENGINE=str(binary),COLI_MODEL=str(metadata),SNAP=str(metadata),COLI_CUDA='0',
                   COLI_VULKAN='0',COLI_THINK='0',Q36_MTP='0',HEAT_FILE=str(trial/'heat'),
                   COLI_USAGE=str(trial/'usage'),PYTHONDONTWRITEBYTECODE='1',HF_HUB_OFFLINE='1',
                   TRANSFORMERS_OFFLINE='1',OMP_NUM_THREADS='2',OMP_THREAD_LIMIT='2',
                   PATH=os.pathsep.join([str(binary.parent),str(python.parent),str(Path(os.environ['SystemRoot'])/'System32')]))
        cmd=[str(python),'-B',str(engine/'c/coli'),'serve','--model',str(metadata),'--model-id','telemetry-trial',
             '--host','127.0.0.1','--port',str(apiport),'--gpu','none','--ram','3','--ctx','512',
             '--ngen','48','--cap','8','--kv-slots','1','--max-queue','1','--no-tune-profile','--no-think']
        job=native.job('Local\\TelemetryTrial-'+secrets.token_hex(16),9)
        with (trial/'private.log').open('wb') as stream, (trial/'private.err').open('wb') as errors:
            handle,_=native.spawn_contained(cmd,env,str(trial),stream,errors,job)
            deadline=time.monotonic()+240
            while time.monotonic()<deadline and native.alive(handle):
                owned=native.job_pids(job)
                listeners=[r for r in native.listeners() if r['port']==apiport]
                if listeners:
                    assert all(r['pid'] in owned for r in listeners)
                    row=fetch_one(clients[0])['data']['slots'][0]
                    if row['engine_state']=='ready':break
                time.sleep(1)
            else:raise RuntimeError('isolated engine failed to become ready')
            assert row['models']==['telemetry-trial'] and row['instance_id']
            client=clients[0]
            ready = fetch_one(client)['data']['telemetry']['engine']['slots'][0]
            log('ready-model', state=ready['state'], context=ready['context_tokens'],
                authorized_model=ready['model_id']=='telemetry-trial', mode=ready['mode'],
                job_memory_known=ready['memory_gib']['working_set'] is not None)
            assert ready['state']=='ready' and ready['context_tokens']==512
            assert ready['model_id']=='telemetry-trial' and ready['instance_id']==row['instance_id']
            request=urllib.request.Request(client['endpoint']+'/v1/chat/stream',
                data=json.dumps(dict(slot_id='s1',model_id='telemetry-trial',instance_id=row['instance_id'],
                    request_id=secrets.token_hex(16),messages=[dict(role='user',content='List the integers from one to thirty.')])).encode(),
                headers={'Authorization':'Bearer '+client['token_file'].read_text(),'Content-Type':'application/json'})
            def consume():
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(
                    context=ssl.create_default_context(cafile=client['ca_cert'])))
                with opener.open(request,timeout=140) as response:
                    kinds=[json.loads(line)['type'] for line in response]
                    return 'done' in kinds and 'delta' in kinds and 'error' not in kinds
            with concurrent.futures.ThreadPoolExecutor(1) as pool:
                generation=pool.submit(consume)
                observed=[]
                observer=dict(client,client_id='instrument-observer',token_file=observer_file)
                observer_seen=False
                while not generation.done():
                    item=fetch_one(client)['data']['telemetry']['engine']['slots'][0]
                    if item['state']=='generating':
                        assert item['instance_id']==row['instance_id']
                        observed.append(item['request'])
                        if not observer_seen and item['request'].get('current_tok_s') is not None:
                            public=fetch_one(observer)['data']['telemetry']['engine']['slots'][0]
                            if public['state']=='generating':
                                assert public['instance_id']==row['instance_id']
                                assert public['request']['current_tok_s'] is not None
                                assert all(public['request'][k] is None for k in
                                           ('prompt_tokens','output_tokens','first_token_s'))
                                observer_seen=True
                    time.sleep(.25)
                assert generation.result(), 'incomplete stream'
            log('generation',samples=len(observed),metrics=observed[-1] if observed else None)
            assert observer_seen
            log('snapshot-observer',state='generating',shared_rate=True,request_counts_private=True)
            counts=[s['output_tokens'] for s in observed if s['output_tokens'] is not None]
            assert len(set(counts))>1 and counts==sorted(counts)
            assert any(all(s[k] is not None and s[k]>0 for k in
                           ('prompt_tokens','first_token_s','current_tok_s','request_mean_tok_s')) for s in observed)
            finished=fetch_one(client)['data']['telemetry']['engine']['slots'][0]
            assert finished['state']=='ready' and all(v is None for v in finished['request'].values())
            log('completed-request-cleared')
    finally:
        if job:native.close(job)
        if handle:native.close(handle)
        for p in reversed(profiles):
            if dispatch(p,dict(v=1,op='read'))['state']=='running':
                assert act(p,'stop')['state']=='stopped'


if __name__=='__main__':
    main()
