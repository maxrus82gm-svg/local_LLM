from pathlib import Path
import datetime,hashlib,json,os,subprocess,sys,time
root=Path(__file__).resolve().parent
name,*argv=sys.argv[1:]
assert name.replace('-','').isalnum() and argv
path=root/'log'/(name+'.txt')
stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
start=time.monotonic()
with path.open('xb') as f:
    run=subprocess.run(argv,stdout=f,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
data=path.read_bytes()
meta=dict(name=name,utc=stamp,cmd=argv,cwd=os.getcwd(),seconds=round(time.monotonic()-start,3),exit=run.returncode,
    log_bytes=len(data),log_sha256=hashlib.sha256(data).hexdigest(),
    env={k:os.environ[k] for k in ('TEMP','TMP','APPDATA','LOCALAPPDATA','PYTHONDONTWRITEBYTECODE','UL_QA_ROOT','UL_QA_PYTHON','OPENSSL_CONF','MGUI_TELEMETRY_SOAK','PYINSTALLER_CONFIG_DIR','PYTHONPATH','UL_COLIBRI_SOURCE') if k in os.environ})
(root/'log'/(name+'.run.json')).write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(name,run.returncode,meta['seconds'])
sys.exit(run.returncode)
