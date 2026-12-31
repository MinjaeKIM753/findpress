import subprocess, sys, time
sys.path.insert(0,"tests/hard")
from cases import CASES
from findpress import win, search
subprocess.Popen(["npx.cmd","--yes","electron@latest","tests/hard/main.js"])
for _ in range(400):
    try: h=win.find_window("findpress hard test"); break
    except LookupError: time.sleep(.2)
time.sleep(3); c=win.read(h); ok=0
for t,q in CASES.items():
    win.press_t="";r=search(q,c); got="-"
    if r:
        try: win.press(r[0])
        except Exception as e: got=repr(e)
        for _ in range(8):
            time.sleep(.1); ti=win.title(h)
            if ti.startswith("hit "): got=ti.split()[1]
            if got==t: break
    ok+=got==t; print("CASE",t,"|",q,"|",r[0].name if r else None,"|",got,"|","OK" if got==t else "MISS")
print("SCORE",ok,len(CASES))
uia,mod=win._api(); req=uia.CreateCacheRequest()
P=dict(name=30005,aid=30011,cls=30012,help=30013,inv=30031,act=30100,desc=30159,full=30159)
for v in [30003,*P.values()]: req.AddProperty(v)
req.TreeScope=7
req.TreeFilter=uia.RawViewCondition
def walk(e,d=0):
    g={k:str(e.GetCachedPropertyValue(v))[:50] for k,v in P.items()}
    print("RAW","  "*d,win.ROLES.get(e.CachedControlType),{k:v for k,v in g.items() if v not in("","False","None")})
    k=e.GetCachedChildren()
    for i in range(k.Length if k else 0): walk(k.GetElement(i),d+1)
walk(uia.ElementFromHandleBuildCache(h,req))
