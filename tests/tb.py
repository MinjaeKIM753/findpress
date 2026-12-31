import asyncio,base64,io,shutil,subprocess,time,sys
sys.path.insert(0,'src')
from findpress import win
win.dpi_aware()
subprocess.Popen(["notepad.exe"]); time.sleep(4)
from mcp import Client, StdioServerParameters, stdio_client
def shot():
    subprocess.run(["powershell","-NoProfile","-Command","Add-Type -A System.Windows.Forms,System.Drawing;$b=[Windows.Forms.Screen]::PrimaryScreen.Bounds;$m=New-Object Drawing.Bitmap $b.Width,$b.Height;[Drawing.Graphics]::FromImage($m).CopyFromScreen(0,0,0,0,$m.Size);$m.Save('s.png')"])
    d=base64.b64encode(open('s.png','rb').read()).decode(); print("IMG-START")
    for i in range(0,len(d),4000): print("IMG:"+d[i:i+4000])
async def go():
    async with Client(stdio_client(StdioServerParameters(command=shutil.which("findpress"),args=["mcp"]))) as c:
        async def t(n,**k):
            r=(await c.call_tool(n,k)).content[0].text; print("##",n,k,"\n"+r); return r
        await t("windows"); await t("buttons",window="Taskbar")
        r=await t("buttons",window="Taskbar",find="notepad")
        await t("show",id=r.splitlines()[1].split()[0],note="여기예요"); time.sleep(2); shot()
asyncio.run(go())
