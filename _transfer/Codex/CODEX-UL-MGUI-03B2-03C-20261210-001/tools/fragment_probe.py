"""Read-only comparison of the unchanged Client test. Timings only, no request data."""
import os,sys,subprocess,pathlib,threading,time,unittest,json,hashlib
P=pathlib.Path
root=P.cwd()
t=P(__file__).resolve().parent
assert P(os.environ['TEMP']).resolve().is_relative_to(t)
base='48e3abafbb61d6dcc5d359f41bd39cc6d697ea31'
assert sys.argv[1] in ('entry','current')
baseline=t/'baseline-modules'
if sys.argv[1]=='entry':
    assert not baseline.is_symlink() and not baseline.is_junction()
    baseline.mkdir(exist_ok=True)
    for name in ('live_manager.py','windows_process.py'):
        raw=subprocess.check_output(['git','show',base+':Manager_Ultra_LLM/'+name])
        path=baseline/name
        if not path.exists():path.write_bytes(raw)
        assert path.read_bytes()==raw
sys.path[:0]=[str(root/'Client_Ultra_LLM'),str(baseline if sys.argv[1]=='entry' else root/'Manager_Ultra_LLM'),str(root/'Manager_Ultra_LLM')]
import live_manager,test_streaming
print(sys.argv[1],hashlib.sha256(P(live_manager.__file__).read_bytes()).hexdigest())
events=[]; started={}; end=None
def measure(frame,event,arg):
    global end
    if end is not None:return
    code=frame.f_code
    if event=='call' and code.co_name=='assertLess' and frame.f_back.f_code.co_filename.endswith('test_streaming.py'):
        end=time.perf_counter()
        print('assertLess elapsed and limit',frame.f_locals['a'],frame.f_locals['b'],flush=True)
        return
    key=(id(frame),event.startswith('c_'))
    if event in ('call','c_call'):
        started[key]=time.perf_counter()
    elif key in started:
        dur=time.perf_counter()-started.pop(key)
        if dur>=.025:
            events.append((round(dur,4),os.path.basename(code.co_filename),code.co_name,getattr(arg,'__name__','') if event.startswith('c_') else ''))
case=test_streaming.FullChainTests('test_colibri_manager_client_browser_http_first_fragment_before_done')
threading.setprofile(measure);sys.setprofile(measure)
r=unittest.TextTestRunner(verbosity=2).run(case)
sys.setprofile(None);threading.setprofile(None)
print(json.dumps(events[-60:]))
sys.exit(not r.wasSuccessful())
