import sys,shutil,json
from pathlib import Path
from entry import safe,t,sha,root
src=t/'candidate/NeuropolisManager-win-x64'
mode=sys.argv[1]
dist=t/mode/src.name
safe(dist)
assert not dist.exists() and dist.parent.parent==t
shutil.copytree(src,dist)
f=dist/'resources/app/tray.cjs'
base=f.read_text('utf8')
orig='''    if (win.isMinimized()) win.restore();
    if (!win.isVisible()) win.show();'''
assert orig in base
s=base.replace(orig,{'showFirst':'''    if (!win.isVisible() || win.isMinimized()) win.show();
    if (win.isMinimized()) win.restore();''',
'alwaysShow':'''    if (win.isMinimized()) win.restore();
    win.show();''',
'focusApp':'''    if (!win.isVisible() || win.isMinimized()) win.show();
    if (win.isMinimized()) win.restore();
    app.focus();''',
'delayFocus':'''    if (win.isMinimized()) win.restore();
    win.show();
    setImmediate(()=>{if(alive()&&win.isVisible())win.focus();});''',
'noTray':orig}[mode])
if mode=='noTray':s=s.replace('tray = new Tray(icon);','throw Error("simulated failure");')
safe(f).write_bytes(s.encode())
print(mode,'task-local experimental copy, changed tray.cjs only',sha(f.read_bytes()))
