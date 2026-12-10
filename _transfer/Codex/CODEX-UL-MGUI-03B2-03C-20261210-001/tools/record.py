import sys, subprocess, json, time, datetime, pathlib, os
base = pathlib.Path(__file__).parent
name, *cmd = sys.argv[1:]
log = base/'log'/(name+'.txt')
started = datetime.datetime.now(datetime.timezone.utc).isoformat()
t=time.monotonic()
with log.open('xb') as f:
    rc=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode
row=dict(name=name,utc=started,cwd=os.getcwd(),cmd=cmd,exit=rc,seconds=round(time.monotonic()-t,3))
with (base/'commands.jsonl').open('a',encoding='utf8') as f: print(json.dumps(row),file=f)
print(name,rc,row['seconds'])
sys.exit(rc)
