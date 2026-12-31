
import subprocess, time, os, tempfile, base64, asyncio
from findpress import win
from mcp import Client
from findpress.mcp_server import build
subprocess.Popen(["npx.cmd","--yes","electron@latest","tests/hard/main.js"])
for _ in range(400):
    try: h=win.find_window("findpress hard test"); break
    except LookupError: time.sleep(.2)
win.dpi_aware(); time.sleep(3)
async def go():
    async with Client(build()) as cl:
        r=await cl.call_tool("buttons",{"window":"hard test","find":"Start free trial"}); print("B",r.content[0].text)
        r=await cl.call_tool("show",{"id":r.content[0].text.split("\n")[1].split()[0],"note":"Step 1. Click here to start the trial"}); print("SHOW",r.content[0].text)
        time.sleep(3)
        f=os.path.join(tempfile.mkdtemp(),"a.png")
        subprocess.run(["powershell","-NoProfile","-c",f"Add-Type -A System.Drawing;$b=New-Object Drawing.Bitmap 1000,640;[Drawing.Graphics]::FromImage($b).CopyFromScreen(0,0,0,0,$b.Size);$b.Save('{f}')"])
        d=base64.b64encode(open(f,"rb").read()).decode(); print("IMG-START"); [print("IMG:"+d[i:i+400]) for i in range(0,len(d),400)]
        r=await cl.call_tool("icons",{"window":"hard test"})
        for x in r.content:
            if x.type=="image": print("IMG-START"); print("IMG:"+x.data)
            else: print("I",x.text)
asyncio.run(go())
