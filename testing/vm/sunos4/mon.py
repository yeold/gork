#!/usr/bin/env python3
"""mon.py WORKDIR CMD... | mon.py WORKDIR -k TEXT: QEMU monitor command, or
type TEXT on the Sun keyboard (sendkey; \\n = ret).

The SS-5 PROM resets its NVRAM on every QEMU start and reads the Sun
keyboard until input-device is switched to ttya; sendkey is how the PROM
console is driven before the serial console takes over.
"""
import os, socket, sys, time

work = sys.argv[1]
s = socket.socket(socket.AF_UNIX)
s.connect(os.path.join(work, "mon.sock"))

def cmd(c):
    s.sendall((c + "\n").encode())
    time.sleep(0.08)

K = {' ': 'spc', '\n': 'ret', '-': 'minus', '=': 'equal', '/': 'slash',
     '.': 'dot', ',': 'comma', ';': 'semicolon', "'": 'apostrophe',
     '\\': 'backslash', '`': 'grave_accent', '[': 'bracket_left',
     ']': 'bracket_right'}
S = {'!': '1', '@': '2', '#': '3', '$': '4', '%': '5', '^': '6', '&': '7',
     '*': '8', '(': '9', ')': '0', '_': 'minus', '+': 'equal', '?': 'slash',
     '>': 'dot', '<': 'comma', ':': 'semicolon', '"': 'apostrophe',
     '|': 'backslash', '~': 'grave_accent', '{': 'bracket_left',
     '}': 'bracket_right'}

if sys.argv[2] == "-k":
    for ch in sys.argv[3].encode().decode("unicode_escape"):
        if ch in S:
            cmd("sendkey shift-" + S[ch])
        elif ch.isupper():
            cmd("sendkey shift-" + ch.lower())
        else:
            cmd("sendkey " + K.get(ch, ch))
else:
    cmd(" ".join(sys.argv[2:]))
    time.sleep(0.5)
    s.settimeout(1)
    out = b""
    try:
        while True:
            out += s.recv(65536)
    except socket.timeout:
        pass
    print(out.decode(errors="replace"))
