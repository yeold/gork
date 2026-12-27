#!/usr/bin/env python3
"""sh.py 'COMMAND' [timeout]: run a shell command on the OPENSTEP guest over
telnet (root, password gork42) and print its output; exits with its status.
Runs inside the container (see ostep.sh).

OPENSTEP's login starts slowly and discards what was typed before its
prompt, so each prompt is waited for before answering."""
import re, socket, sys, time

IAC, DONT, DO, WONT, WILL, SB, SE = 255, 254, 253, 252, 251, 250, 240
ECHO, SGA = 1, 3
timeout = int(sys.argv[2]) if len(sys.argv) > 2 else 600
s = socket.create_connection(("127.0.0.1", 2323), timeout=timeout)
buf = b""


def feed():
    global buf
    try:
        d = s.recv(65536)
    except socket.timeout:
        sys.stderr.write("TIMEOUT, have: %r\n" % buf[-300:])
        raise
    if not d:
        sys.stderr.write("closed, have: %r\n" % buf[-300:])
        raise EOFError
    out, i = b"", 0
    while i < len(d):
        c = d[i]
        if c == IAC and i + 2 < len(d) and d[i + 1] in (DO, DONT, WILL, WONT):
            cmd, opt = d[i + 1], d[i + 2]
            if cmd == WILL:
                s.sendall(bytes([IAC, DO if opt in (ECHO, SGA) else DONT, opt]))
            elif cmd == DO:
                s.sendall(bytes([IAC, WILL if opt == SGA else WONT, opt]))
            i += 3
            continue
        if c == IAC and i + 1 < len(d) and d[i + 1] == SB:
            j = d.find(bytes([IAC, SE]), i)
            i = j + 2 if j >= 0 else len(d)
            continue
        out += bytes([c])
        i += 1
    buf += out


def until(pat):
    global buf
    while not re.search(pat, buf):
        feed()
    m = re.search(pat, buf)
    r = buf[:m.start()]
    buf = buf[m.end():]
    return r, m


until(rb"login: $")
s.sendall(b"root\r\n")
until(rb"Password:")
s.sendall(b"gork42\r\n")
until(rb"ostep:\d+# ")
time.sleep(1)
s.sendall(b"exec /bin/sh\r\n")
time.sleep(1)
s.sendall(b"stty -echo; PS1='@@P@@ '; export PS1\r\n")
until(rb"@@P@@ ")
time.sleep(1)
s.settimeout(0.5)
try:
    while s.recv(65536):
        pass
except socket.timeout:
    pass
s.settimeout(timeout)
buf = b""
s.sendall(sys.argv[1].encode() + b"\r\necho @@RC=$?@@\r\n")
out, m = until(rb"@@RC=(\d+)@@")
out = out.replace(b"\r\n", b"\n").replace(b"@@P@@ ", b"")
sys.stdout.write(out.decode("latin-1"))
s.sendall(b"exit\r\n")
sys.exit(int(m.group(1)))
