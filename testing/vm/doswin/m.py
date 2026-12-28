#!/usr/bin/env python3
"""m.py CMD...: talk to the QEMU monitor.
  raw 'text'   a monitor command          key NAME...   sendkey each
  type 'text'  type text                  shot          screendump to /vm/s.png
  text         print the 80x25 text screen
"""
import re, socket, subprocess, sys, time
KEYS = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", ".": "dot", "/": "slash",
        ",": "comma", ";": "semicolon", "\\": "backslash", "\b": "backspace", "'": "apostrophe"}
SHIFT = {":": "semicolon", '"': "apostrophe", "_": "minus", ">": "dot", "<": "comma",
         "?": "slash", "*": "8", "%": "5", "&": "7", "|": "backslash", "!": "1", "(": "9", ")": "0", "~": "grave_accent", "+": "equal"}
s = socket.socket(socket.AF_UNIX); s.connect("/vm/mon.sock")
def cmd(c):
    s.sendall(c.encode() + b"\n"); out = b""; s.settimeout(3)
    while not out.rstrip().endswith(b"(qemu)"):
        try: d = s.recv(65536)
        except socket.timeout: break
        if not d: break
        out += d
    return out.decode("latin1")
cmd("")
a = sys.argv[1:]
if a[0] == "raw": print(cmd(a[1]))
elif a[0] == "key":
    for k in a[1:]: cmd("sendkey " + k); time.sleep(0.15)
elif a[0] == "type":
    for ch in a[1]:
        k = KEYS.get(ch) or ("shift-" + SHIFT[ch] if ch in SHIFT else "shift-" + ch.lower() if ch.isupper() else ch)
        cmd("sendkey " + k); time.sleep(0.08)
elif a[0] == "shot":
    cmd("screendump /vm/s.ppm"); time.sleep(0.5)
    subprocess.run("pnmtopng /vm/s.ppm > /vm/s.png 2>/dev/null", shell=True)
elif a[0] == "text":
    out = cmd("xp /2000hx 0xb8000")
    w = [int(x, 16) for l in out.splitlines() if ":" in l for x in re.findall(r"0x([0-9a-f]{4})", l.split(":", 1)[1])]
    ch = "".join(chr(x & 255) if 32 <= (x & 255) < 127 else " " for x in w)
    print("\n".join(r for r in (ch[i:i+80].rstrip() for i in range(0, len(ch), 80)) if r))
