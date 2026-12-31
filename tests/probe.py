import subprocess, sys, time, os, collections, pathlib
from findpress import win, from_tree
url = pathlib.Path("tests/web/page.html").resolve().as_uri()
kind = sys.argv[1]
if kind == "electron":
    subprocess.Popen(["npx.cmd","--yes","electron@latest","tests/web/main.js"], shell=False)
else:
    exe = r"C:\Program Files\Google\Chrome\Application\chrome.exe" if kind=="chrome" else r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    subprocess.Popen([exe,"--no-first-run","--no-default-browser-check","--user-data-dir="+os.path.abspath("prof-"+kind),url])
for _ in range(400):
    try: h=win.find_window("findpress web test"); break
    except LookupError: time.sleep(.2)
time.sleep(4)
want=["API 및 서비스 사용 설정","기본 메뉴","Cloud Shell 활성화","openNotifications","7일","나중에 알림","프로젝트 선택","프로필 사진","리소스 검색","기간","개요","세부정보","그림자 버튼","안쪽 프레임 버튼","Service 3 API","Service 59 API"]
t0=time.time()
for i in range(6):
    a=time.time(); c=win.read(h); b=time.time()
    names={x.name for x in c}
    print(kind,i,"at",round(a-t0,2),"took",round(b-a,2),"n",len(c),"missing",[w for w in want if w not in names])
    time.sleep(.4)
uia,mod=win._api()
req=uia.CreateCacheRequest()
P=dict(role=30003,name=30005,aid=30011,cls=30012,inv=30031,tog=30041,sel=30036,exp=30028,foc=30009,act=30100,pid=30002)
for v in P.values(): req.AddProperty(v)
req.TreeScope=7
def walk(e,d=0):
    g={k:e.GetCachedPropertyValue(v) for k,v in P.items()}
    if win.ROLES.get(g['role']) not in ("Text",) and (g['inv'] or g['act'] or g['foc']) and not str(g['name']).startswith('Service'): print("  "*min(d,3),win.ROLES.get(g['role']),g)
    k=e.GetCachedChildren()
    for i in range(k.Length if k else 0): walk(k.GetElement(i),d+1)
walk(uia.ElementFromHandleBuildCache(h,req))
