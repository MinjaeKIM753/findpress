import base64, subprocess, sys, tempfile, time, os
sys.path.insert(0, "tests")
from findpress import app, win
f = os.path.join(tempfile.mkdtemp(), "a.png")
subprocess.Popen(["notepad.exe"]); subprocess.Popen(["powershell","-NoProfile","-STA","-ExecutionPolicy","Bypass","-File","tests/form.ps1",f+".log"]); time.sleep(6)
for h, t in win.windows(): print("WIN", win.app_name(h), t)
app.words = lambda: app.ENGLISH
h = win.find_window(sys.argv[1]); win.focus(h)
p = app.Palette("ctrl+alt+shift+f8"); p.open(h)
def spin(s):
    e = time.time()+s
    while time.time()<e: p.root.update(); time.sleep(.02)
spin(4); print("N", len(p.commands or []), p.error, p.root.winfo_viewable())
for q in sys.argv[2:]:
    p.text.set(q); spin(.5)
    x,y,w,hh = p.root.winfo_rootx(),p.root.winfo_rooty(),p.root.winfo_width(),p.root.winfo_height()
    subprocess.run(["powershell","-NoProfile","-c",f"Add-Type -A System.Drawing;$b=New-Object Drawing.Bitmap {w+80},{hh+80};[Drawing.Graphics]::FromImage($b).CopyFromScreen({x-40},{y-40},0,0,$b.Size);$b.Save('{f}')"])
    d = base64.b64encode(open(f,"rb").read()).decode()
    print("IMG-START"); [print("IMG:"+d[i:i+400]) for i in range(0,len(d),400)]
