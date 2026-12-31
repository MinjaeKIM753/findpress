import subprocess, sys, time
sys.path.insert(0,"tests/hard")
from cases import CASES
from findpress import win, search
subprocess.Popen(["npx.cmd","--yes","electron@latest","tests/hard/main.js"])
for _ in range(400):
    try: h=win.find_window("findpress hard test"); break
    except LookupError: time.sleep(.2)
win.dpi_aware(); win.focus(h); time.sleep(3)
from findpress import see
print("OCR",see.available())
t0=time.time()
for c in win.reads(h): print("READ",round(time.time()-t0,2),len(c),sum(x.role=="Seen" for x in c))
t0=time.time()
try: print("PHRASES",[p[0] for p in see.phrases(h)],round(time.time()-t0,2))
except Exception as e: print("PHRASES",repr(e))
print("NAMES",[(x.label,x.aliases[:2],x.role) for x in c if x.in_page or x.role=="Seen"])
ok=0
for t,q in CASES.items():
    before=win.title(h);r=search(q,c); got="-"
    if r:
        try: how=win.press(r[0],h)
        except Exception as e: got=how=repr(e)
        for _ in range(8):
            time.sleep(.1); ti=win.title(h)
            if ti!=before and ti.startswith("hit "): got=ti.split()[1]; break
    ok+=got==t; print("CASE",t,"|",q,"|",r[0].label if r else None,"|",how if r else "","|",got,"|","OK" if got==t else "MISS")
print("SCORE",ok,len(CASES))
import asyncio
from mcp import Client
from findpress.mcp_server import build
async def go():
    async with Client(build()) as cl:
        print("TOOLS",[x.name for x in (await cl.list_tools()).tools])
        for name,args in (("windows",{}),("buttons",{"window":"hard test","find":"Click Start free trial"}),("icons",{"window":"hard test"}),("buttons",{"window":"hard test"})):
            r=await cl.call_tool(name,args); print("MCP",name,r.is_error,[getattr(x,"text",None) or x.type for x in r.content])
        r=await cl.call_tool("buttons",{"window":"hard test","find":"Start free trial"}); key=r.content[0].text.split("\n")[1].split()[0]
        r=await cl.call_tool("show",{"id":key,"note":"Click here to start the trial"}); print("MCP show",r.content[0].text)
asyncio.run(go()); time.sleep(3)
import base64,os,tempfile
f=os.path.join(tempfile.mkdtemp(),"a.png")
subprocess.run(["powershell","-NoProfile","-c",f"Add-Type -A System.Drawing;$b=New-Object Drawing.Bitmap 1000,500;[Drawing.Graphics]::FromImage($b).CopyFromScreen(0,0,0,0,$b.Size);$b.Save('{f}')"])
d=base64.b64encode(open(f,"rb").read()).decode(); print("IMG-START"); [print("IMG:"+d[i:i+400]) for i in range(0,len(d),400)]
