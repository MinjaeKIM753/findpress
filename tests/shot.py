import base64, subprocess, tempfile, time, os
from findpress import app, win
f=os.path.join(tempfile.mkdtemp(),"a.png")
subprocess.Popen(["notepad.exe"]); time.sleep(5)
h=win.find_window("Notepad"); win.focus(h); p=app.Palette("ctrl+alt+shift+f8"); p.open(h)
e=time.time()+2
while time.time()<e: p.root.update(); time.sleep(.02)
r=p.root; w,hh=r.winfo_width(),r.winfo_height()
subprocess.run(["powershell","-NoProfile","-c",f"Add-Type -A System.Drawing;$b=New-Object Drawing.Bitmap {w},{hh};[Drawing.Graphics]::FromImage($b).CopyFromScreen({r.winfo_rootx()},{r.winfo_rooty()},0,0,$b.Size);$b.Save('{f}')"])
d=base64.b64encode(open(f,"rb").read()).decode(); print("IMG-START"); [print("IMG:"+d[i:i+400]) for i in range(0,len(d),400)]
