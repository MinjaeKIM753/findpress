import ctypes, sys, time, threading
sys.path.insert(0, "tests")
from test_windows import tap
from findpress import app, win
u = ctypes.WinDLL("user32")
def run(label, fix):
    p = app.Palette("ctrl+alt+shift+f8"); log=[]; t0=time.time()
    say=lambda *a: log.append((round(time.time()-t0,2),)+a)
    o,c=p.open,p.close
    def op(h): say("open",h); o(h); say("viewable",p.root.winfo_viewable())
    def cl(): say("close"); c()
    p.open,p.close=op,cl
    if fix:
        p.root.unbind("<FocusOut>")
        p.root.bind("<FocusOut>", lambda e: p.root.after(100, lambda: p.close() if p.root.focus_get() is None else say("kept",str(p.root.focus_get()))))
    for ev in ("<FocusIn>","<FocusOut>"):
        p.root.bind(ev, lambda e,ev=ev: say(ev,str(e.widget),str(e.detail)), add="+")
    def spin(s):
        e=time.time()+s
        while time.time()<e: p.root.update(); time.sleep(.01)
    spin(.5); say("fg",win.foreground())
    tap(0x11,0x12,0x10,0x77); say("tapped"); spin(3)
    say("end viewable",p.root.winfo_viewable(),"fg",win.foreground(),"mine",u.GetAncestor(p.root.winfo_id(),2),"err",p.error,"queue",p.events.qsize())
    print("==",label); [print(" ",*x) for x in log]; p.root.destroy()
run(sys.argv[1], sys.argv[1]=="fix")
