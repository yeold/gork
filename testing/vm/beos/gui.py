#!/usr/bin/env python3
"""gui.py: BeOS GUI driver over the QEMU monitor (PS/2 relative mouse,
QEMU key names).  The pointer is pushed back to (0,0) and moved in 1-pixel
steps; the BeOS driver maps 1 monitor unit to about F pixels."""
import os, socket, sys, time

W = os.environ.get("GORK_VM_BEOS") or os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")), "beos")
F = float(os.environ.get("F", "1.16"))
S = None

def cmd(c):
    global S
    if S is None:
        S = socket.socket(socket.AF_UNIX)
        S.connect(os.path.join(W, "mon.sock"))
        S.settimeout(5)
        cmd("")
    S.sendall((c + "\n").encode())
    out = b""
    try:
        while True:
            d = S.recv(65536)
            if not d:
                break
            out += d
            if out.rstrip().endswith(b"(qemu)"):
                break
    except socket.timeout:
        pass
    return out.decode(errors="replace")

def move(x, y):
    # one monitor connection only (QEMU's monitor socket takes a single
    # client): a second socket for the moves would disconnect the command
    # socket and the following click would go nowhere.  Steps at 0.02 s;
    # the BeOS PS/2 mapping is about 1.16 px per monitor unit.
    x, y = round(x / F), round(y / F)
    for _ in range(20):
        cmd("mouse_move -40 -40")
    time.sleep(0.2)
    for i in range(max(x, y)):
        cmd("mouse_move %d %d" % (1 if i < x else 0, 1 if i < y else 0))
        time.sleep(0.02)
    time.sleep(0.2)

def click(button=1):
    cmd("mouse_button %d" % button); time.sleep(0.25)
    cmd("mouse_button 0"); time.sleep(0.15)

def at(x, y, button=1):
    move(x, y); click(button)

def shot(name="shot"):
    """Take a PPM screenshot and return (w, h, RGB bytes)."""
    path = os.path.join(W, name + ".ppm")
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass
    cmd("screendump /vm/" + name + ".ppm")
    for _ in range(200):
        time.sleep(0.05)
        try:
            d = open(path, "rb").read()
        except FileNotFoundError:
            continue
        parts = []
        i = 0
        try:
            while len(parts) < 4:
                while d[i:i + 1].isspace():
                    i += 1
                if d[i:i + 1] == b"#":
                    while d[i:i + 1] not in (b"\n", b""):
                        i += 1
                    continue
                j = i
                while not d[j:j + 1].isspace():
                    j += 1
                parts.append(d[i:j])
                i = j
            i += 1
            w, h = int(parts[1]), int(parts[2])
            need = w * h * 3
            if len(d) >= i + need:
                return w, h, d[i:i + need]
        except (IndexError, ValueError):
            pass
    sys.exit("gui.py: no complete screenshot %s" % path)

def bright(w, h, px, x0, y0, x1, y1, thresh=170):
    n = 0
    tot = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = (y * w + x) * 3
            if px[p] > thresh and px[p + 1] > thresh and px[p + 2] > thresh:
                n += 1
            tot += 1
    return n * 100 // max(1, tot)

def key(k, n=1):
    for _ in range(n):
        cmd("sendkey " + k); time.sleep(0.1)

K = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", ".": "dot",
     "/": "slash", ",": "comma", ";": "semicolon", "\\": "backslash",
     "'": "apostrophe", "[": "bracket_left", "]": "bracket_right",
     "`": "grave_accent", "\t": "tab"}
SH = {":": "semicolon", '"': "apostrophe", "_": "minus", ">": "dot",
      "<": "comma", "?": "slash", "*": "8", "+": "equal", "!": "1",
      "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7",
      "(": "9", ")": "0", "|": "backslash", "{": "bracket_left",
      "}": "bracket_right", "~": "grave_accent"}

def typ(text, delay=0.16):
    for ch in text:
        if ch in K:
            k = K[ch]
        elif ch in SH:
            k = "shift-" + SH[ch]
        elif ch.isupper():
            k = "shift-" + ch.lower()
        else:
            k = ch
        cmd("sendkey " + k); time.sleep(delay)
