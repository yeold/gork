# Ask the 86Box main window to close (WM_DELETE_WINDOW), as a window manager would.
from Xlib import display, X, protocol
d = display.Display(":1")
wm_del = d.intern_atom("WM_DELETE_WINDOW"); wm_proto = d.intern_atom("WM_PROTOCOLS")
def walk(w):
    for c in w.query_tree().children:
        n = c.get_wm_name()
        if n and "86Box" in n and c.get_attributes().map_state == X.IsViewable:
            yield c
        yield from walk(c)
for w in walk(d.screen().root):
    ev = protocol.event.ClientMessage(window=w, client_type=wm_proto, data=(32, [wm_del, X.CurrentTime, 0, 0, 0]))
    w.send_event(ev); print("closed", w.get_wm_name())
d.flush()
