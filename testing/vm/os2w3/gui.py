#!/usr/bin/env python3
"""gui.py: the OS/2 Warp 4 graphical installer driver over the QEMU
monitor (PS/2 relative mouse and QEMU key names).

The pointer is clamped to (0,0) first, then moved by mouse_move units:
in the 640x480 installer one monitor unit moves the pointer about 0.88 px
in x and 0.49 px in y.  set_scale() changes those factors (for example
if a different QEMU or desktop runs at another resolution).
"""
import os, re, select, socket, sys, time

W = os.environ.get("GORK_VM_OS2W3") or os.path.join(
    os.environ.get("GORK_VM", os.path.expanduser("~/.cache/gork-vm")), "os2w3")
SX = float(os.environ.get("OS2_SX", "0.88"))
SY = float(os.environ.get("OS2_SY", "0.49"))
S = None


def cmd(c):
    global S
    if S is None:
        S = socket.socket(socket.AF_UNIX)
        S.connect(os.path.join(W, "mon.sock"))
        S.settimeout(5)
        time.sleep(0.2)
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


def mcmd(c, pause=0.01):
    """Send a monitor command without waiting for the prompt.

    QEMU echoes the command and answers on the same socket; draining the
    replies keeps the socket from filling while a long mouse_move burst
    runs (the send then blocks and times out)."""
    global S
    if S is None:
        cmd("")
    S.sendall((c + "\n").encode())
    time.sleep(pause)
    while True:
        r, _, _ = select.select([S], [], [], 0.002)
        if not r:
            break
        try:
            if not S.recv(65536):
                break
        except OSError:
            break


def shot(name="shot"):
    path = os.path.join(W, name + ".ppm")
    # early in a QEMU boot a screendump may fail or lag; try again
    for _ in range(6):
        try:
            os.unlink(path)
        except OSError:
            pass
        cmd("screendump /vm/" + name + ".ppm")
        for _ in range(60):
            time.sleep(0.05)
            try:
                d = open(path, "rb").read()
            except OSError:
                continue
            m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+(\d+)\s", d)
            if not m:
                continue
            w, h = int(m.group(1)), int(m.group(2))
            px = d[m.end():]
            if len(px) >= w * h * 3:
                return w, h, px[:w * h * 3]
        time.sleep(0.5)
    raise RuntimeError("gui.py: no complete screenshot %s" % path)


def clamp():
    for _ in range(40):
        mcmd("mouse_move -100 -100", 0.01)
    time.sleep(0.25)


def move_to(x, y):
    """Clamp to the top-left, then move in 3-unit steps 0.03 s apart.

    OS/2's mouse driver accelerates fast bursts (our 25-step move to the
    Next button flew to the bottom-right corner), so the step size and
    the gap are the ones the October mouse.py used."""
    clamp()
    dx, dy = int(round(x / SX)), int(round(y / SY))
    n = max(abs(dx), abs(dy)) // 3 + 1
    for i in range(n):
        mcmd("mouse_move %d %d" % (dx * (i + 1) // n - dx * i // n,
                                   dy * (i + 1) // n - dy * i // n), 0.03)
    time.sleep(0.25)


def click(button=1):
    mcmd("mouse_button %d" % button, 0.03)
    time.sleep(0.15)
    mcmd("mouse_button 0", 0.03)
    time.sleep(0.2)


def at(x, y, button=1):
    move_to(x, y)
    click(button)


def keys(k, n=1, wait=0.06):
    for _ in range(n):
        mcmd("sendkey " + k, wait)


K = {" ": "spc", "\n": "ret", "-": "minus", "=": "equal", ".": "dot",
     "/": "slash", ",": "comma", ";": "semicolon", "\\": "backslash",
     "'": "apostrophe", "[": "bracket_left", "]": "bracket_right",
     "`": "grave_accent", "\t": "tab"}
SH = {":": "semicolon", '"': "apostrophe", "_": "minus", ">": "dot",
      "<": "comma", "?": "slash", "*": "8", "+": "equal", "!": "1",
      "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7",
      "(": "9", ")": "0", "|": "backslash", "{": "bracket_left",
      "}": "bracket_right", "~": "grave_accent"}


def typ(text, delay=0.08):
    for ch in text:
        if ch in K:
            k = K[ch]
        elif ch in SH:
            k = "shift-" + SH[ch]
        elif ch.isupper():
            k = "shift-" + ch.lower()
        else:
            k = ch
        mcmd("sendkey " + k, delay)


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "click":
        at(int(sys.argv[2]), int(sys.argv[3]))
    elif len(sys.argv) >= 3 and sys.argv[1] == "key":
        keys(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    elif len(sys.argv) >= 3 and sys.argv[1] == "type":
        typ(sys.argv[2])
    else:
        sys.exit(__doc__)
